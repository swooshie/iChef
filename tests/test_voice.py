from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef.app import app
from ichef.voice import api


class VoiceTests(TestCase):
    def setUp(self):
        self.c = self.enterContext(TestClient(app))
        self.headers = {"Content-Type": "application/octet-stream"}

    def test_page(self):
        self.assertIn("Hands-free", self.c.get("/voice/").text)
        self.assertEqual(self.c.get("/voice/capture.js").status_code, 200)
        self.assertEqual(self.c.get("/voice/models.py").status_code, 404)

    def test_spoken_meal_prompt(self):
        with patch("ichef.app.kitchen", return_value={"warnings": []}):
            reply = self.c.post("/chat", json={"messages":[{"role":"user","content":"What shall I cook?"}]})
            self.assertIn("would you prefer", reply.json()["content"])

    def test_audio_limits(self):
        self.assertEqual(self.c.post("/voice/listen", json={}).status_code, 415)
        for length, expected in [(10,422), (3201,422), (api.MAX_BYTES + 2,413)]:
            reply = self.c.post("/voice/listen", content=bytes(length), headers=self.headers)
            self.assertEqual(reply.status_code, expected)

    def test_silence(self):
        with patch.object(api, "recognizer") as engine:
            reply = self.c.post("/voice/listen", content=bytes(32000), headers=self.headers)
            self.assertEqual(reply.json(), {"text":""})
            engine.assert_not_called()

    def test_transcript_only(self):
        with patch.object(api, "transcribe", return_value="I made soup"):
            reply = self.c.post("/voice/listen", content=bytes(32000), headers=self.headers)
            self.assertEqual(reply.json(), {"text":"I made soup"})

    def test_playback(self):
        with patch.object(api, "synthesize", return_value=b"RIFF"):
            response = self.c.post("/voice/speak", json={"text":"Hello"})
            self.assertEqual(response.headers["content-type"], "audio/wav")
            self.assertEqual(response.headers["cache-control"], "no-store")
        for text in ("  ", "x"*2001):
            self.assertEqual(self.c.post("/voice/speak",json={"text":text}).status_code,422)

    def test_missing_model(self):
        with patch.object(api, "synthesize", side_effect=FileNotFoundError):
            self.assertEqual(self.c.post("/voice/speak",json={"text":"Hello"}).status_code,503)
