from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from ichef import app


class ChatTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(app, "DB", Path(folder.name) / "test.db"))
        self.client = self.enterContext(TestClient(app.app))
        self.post = self.enterContext(patch("ichef.app.httpx.Client.post", autospec=True))
        self.turn = {"role": "user", "content": "I have rice."}

    def send(self, *messages):
        return self.client.request("POST", "/chat", json={"messages": messages})

    def test_conversation(self):
        self.assertEqual(self.client.get("/").json()["model"], app.MODEL)
        self.client.request("POST", "/stock", json={"name": "Basil", "kind": "spice"})
        self.post.return_value = httpx.Response(
            200, request=httpx.Request("POST", "http://localhost"),
            json={"message": {"content": '{"answer":"Try fried rice. \U0001f95a"}'}},
        )
        turns = [self.turn, {"role": "assistant", "content": "Any eggs?"},
                 {"role": "user", "content": "Yes"}]
        self.assertEqual(self.send(*turns).json()["content"], "Try fried rice.")
        self.assertEqual(self.post.call_args.kwargs["json"]["messages"][1:], turns)
        self.assertIn("Basil", self.post.call_args.kwargs["json"]["messages"][0]["content"])

    def test_invalid_input(self):
        for turns in [[], [self.turn, self.turn], [dict(self.turn, role="system")],
                      [dict(self.turn, content=" ")]]:
            self.assertEqual(self.send(*turns).status_code, 422)
        self.post.assert_not_called()

    def test_offline(self):
        self.post.side_effect = httpx.ConnectError("offline")
        self.assertEqual(self.send(self.turn).status_code, 503)

    def test_slow_model(self):
        self.post.side_effect = httpx.ReadTimeout("warming up")
        self.assertEqual(self.send(self.turn).status_code, 504)

    def test_missing_model(self):
        self.post.return_value = httpx.Response(404)
        self.assertIn("ollama pull", self.send(self.turn).json()["detail"])

    def test_empty_reply(self):
        self.post.return_value = httpx.Response(
            200, request=httpx.Request("POST", "http://localhost"), json={}
        )
        self.assertEqual(self.send(self.turn).status_code, 502)
