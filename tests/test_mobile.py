import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef import server


class MobileTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.access = Path(root) / "access.json"
        self.enterContext(patch.object(server, "ACCESS", self.access))
        self.phone = self.enterContext(TestClient(server.kitchen, base_url="http://127.0.0.1:8016"))
        self.owner = {"Tailscale-User-Login": "chef@example.org"}

    def configure(self):
        self.access.write_text(json.dumps({"login": "chef@example.org", "host": "kitchen.example.org"}),
                               encoding="utf-8-sig")

    def test_private_by_default(self):
        self.assertEqual(self.phone.get("/voice/", headers=self.owner).status_code, 403)
        self.configure()
        self.assertEqual(self.phone.get("/kitchen").status_code, 403)
        other = {"Tailscale-User-Login": "other@example.org"}
        self.assertEqual(self.phone.get("/kitchen", headers=other).status_code, 403)
        forged = dict(self.owner, Origin="https://another.example.org")
        self.assertEqual(self.phone.post("/chat", headers=forged).status_code, 403)
        self.assertEqual(self.phone.get("/docs", headers=self.owner).status_code, 404)

    def test_home_screen(self):
        self.configure()
        self.phone.headers.update(self.owner)
        self.assertIn("apple-touch-icon", self.phone.get("/").text)
        manifest = self.phone.get("/voice/manifest.webmanifest").json()
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["start_url"], "/voice/")
        for icon in manifest["icons"]:
            self.assertEqual(self.phone.get("/voice/" + icon["src"]).headers["content-type"], "image/png")
        response = self.phone.post("/voice/phrases", json={"text": "Hello."},
                                   headers={"Origin": "https://kitchen.example.org"})
        self.assertEqual(response.json(), ["Hello."])

    def test_local(self):
        with TestClient(server.kitchen, base_url="http://127.0.0.1:8015") as desktop:
            self.assertEqual(desktop.get("/voice/").status_code, 200)
