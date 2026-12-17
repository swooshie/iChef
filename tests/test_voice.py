from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef.app import app
from ichef.voice import api


class VoiceTests(TestCase):
    def setUp(self):
        self.c = self.enterContext(TestClient(app))
        self.headers = {"Content-Type": "application/octet-stream"}

    def test_phrases(self):
        reply = self.c.post("/voice/phrases", json={"text": "Allow 10 mins mins. Stir for 1 min."})
        self.assertEqual(reply.json(), ["Allow 10 minutes.", "Stir for 1 minute."])

    def test_only_preview_question_is_spoken(self):
        question = "Should I log toast and update your pantry?"
        text = question + "\nBread - use 2, leaving 3\nSay yes or cancel."
        self.assertEqual(self.c.post("/voice/phrases", json={"text":text}).json(), [question])

    def test_exhausted_suggestions(self):
        reply = api.spoken("You've seen all the matches. Here are the options again.\n"
                           "Top pick - Toast (about 5 min) - Bread")
        self.assertIn("seen all", reply)
        self.assertNotIn("Toast", reply)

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

    def test_local_fallback(self):
        def write(text, wav):
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(bytes(32))

        with patch.object(api, "kokoro", side_effect=FileNotFoundError), patch.object(api, "speaker") as piper:
            piper.return_value.synthesize_wav.side_effect = write
            with self.assertLogs(api.__name__, level="WARNING"):
                self.assertTrue(api.synthesize("Test").startswith(b"RIFF"))
            piper.return_value.synthesize_wav.assert_called_once()

    def test_only_top_pick_is_spoken(self):
        text = ("Using pantry order because model ranking was unavailable.\n"
                "Top pick - Egg toast (about 12 min) - Bread, Eggs\n"
                "Alternative 1 - Soup (about 30 min) - Lentils")
        with patch.object(api, "synthesize", return_value=b"RIFF") as tts:
            self.c.post("/voice/speak", json={"text": text})
            tts.assert_called_once_with("I'd go with Egg toast. It takes about 12 minutes. "
                                        "The other options are below.")

    def test_prep_and_single_option(self):
        line = "Top pick - Beans (Soak beans (1 hr) + prep and cook about 20 min, total 1 hr 20 min) - Beans"
        reply = api.spoken(line)
        self.assertIn("Soak beans", reply)
        self.assertIn("1 hour 20 minutes in total", reply)
        self.assertNotIn("below", reply)
        self.assertEqual(api.spoken("Confirm 2 eggs?"), "Confirm 2 eggs?")
