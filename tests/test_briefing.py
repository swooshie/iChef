import base64
import os
from requests import Response
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef import app, briefing, kitchen, notifications


class BriefingTests(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.path = folder / "fake.db"
        self.enterContext(patch.object(app, "DB", self.path))
        self.enterContext(patch.object(notifications, "KEY", folder / "test.pem"))
        self.client = self.enterContext(TestClient(app.app))
        self.day = date(2026, 1, 10)

    def test_oats_timing_and_stock(self):
        with kitchen.kitchen(self.path) as db:
            for name in ("Oats", "Milk"):
                kitchen.insert_stock(db, kitchen.Stock(name=name, kind="grocery"))
            before = kitchen.snapshot(db, self.day)
            today, tomorrow = briefing.briefings(db, self.day)
            self.assertEqual(today["cards"][0]["dish"], "Warm oatmeal")
            self.assertEqual(tomorrow["cards"][0]["label"], "Prep tonight")
            self.assertIn("8 hr", tomorrow["cards"][0]["timing"])
            self.assertEqual(tomorrow["day"], self.day + timedelta(days=1))
            self.assertEqual(kitchen.snapshot(db, self.day), before)

    def test_routine(self):
        with kitchen.kitchen(self.path) as db:
            for ago in (7,14):
                briefing.observe(db, "I'm going to the office", self.day-timedelta(days=ago))
            self.assertIn("Usually office", briefing.routine(db, self.day, None))
            self.assertIsNone(briefing.observe(db, "I might go to the gym", self.day))
            briefing.observe(db, "I am working from home today", self.day)
            self.assertEqual(briefing.routine(db, self.day, None), "WFH")
            briefing.observe(db, "I have gym tomorrow", self.day)
            self.assertEqual(briefing.routine(db, self.day+timedelta(days=1), None), "gym")

    def test_breakfast_choice_does_not_repeat_menu_or_log_food(self):
        for name in ("Bread", "Butter", "Oats"):
            self.client.post("/stock",json=dict(kind="grocery", name=name))
        before = self.client.get("/kitchen").json()
        messages = [{"role":"user","content":"What's for breakfast tomorrow?"}]
        with patch.object(app, "generate", return_value={"picks":[1,2]}) as model:
            reply = self.client.post("/chat",json={"messages":messages}).json()
            self.assertIn("Butter toast",reply["content"])
            model.reset_mock()
            messages.extend([reply, {"role":"user","content":"I'm gonna make a butter toast."}])
            answer = self.client.post("/chat",json={"messages":messages}).json()["content"]
            model.assert_not_called()
        self.assertIn("Butter toast it is!",answer)
        self.assertNotIn("Alternative",answer)
        plans = self.client.get("/briefings").json()
        self.assertEqual(plans[1]["cards"][0]["dish"], "Butter toast")
        self.assertIn("Your pick",plans[1]["cards"][0]["label"])
        self.assertEqual(before,self.client.get("/kitchen").json())

    def test_chat_signal(self):
        response = self.client.post("/chat", json={"messages":[{"role":"user","content":"I'm in the office today"}]})
        self.assertIn("office", response.json()["content"])
        self.assertEqual(self.client.get("/briefings").json()[0]["routine"], "office")

    def test_real_push_encryption_without_network(self):
        notifications.public_key()
        phone = notifications.Vapid()
        phone.generate_keys()
        raw = phone.public_key.public_bytes(notifications.Encoding.X962,
                                            notifications.PublicFormat.UncompressedPoint)
        device = notifications.Device(endpoint="https://web.push.apple.com/example",
            keys={"auth":base64.urlsafe_b64encode(os.urandom(16)).decode(),
                  "p256dh":base64.urlsafe_b64encode(raw).decode()})
        response = Response()
        response.status_code = 201
        with patch("requests.sessions.Session.send", return_value=response) as send:
            notifications.deliver(device, "morning")
            request = send.call_args.args[0]
            self.assertEqual(request.headers["Content-Encoding"], "aes128gcm")
            self.assertIn("Authorization", request.headers)
            self.assertNotIn(b"morning", request.body)

    def test_push_enrollment_and_delivery(self):
        self.assertEqual(len(self.client.get("/push/key").json()["key"]), 87)
        def key(size):
            return base64.urlsafe_b64encode(bytes(size)).decode()
        body = dict(endpoint="https://example.org/test", keys=dict(p256dh=key(65), auth=key(16)))
        self.assertEqual(self.client.post("/push/device",json=body).status_code, 422)
        body["endpoint"] = "https://web.push.apple.com/example"
        self.assertTrue(self.client.post("/push/device",json=body).json()["enabled"])
        with patch.object(notifications, "webpush") as push:
            for hour in (5,6,6,13,20):
                period = "morning" if hour < 20 else "evening"
                notifications.send_due(self.path,period,datetime(2026,1,10,hour))
            self.assertEqual(push.call_count,2)
            self.assertEqual(push.call_args.kwargs["data"], '{"period": "evening"}')
            self.client.post("/push/device?remove=true",json=body)
            notifications.send_due(self.path,"morning",datetime(2026,1,11,6))
            self.assertEqual(push.call_count,2)
