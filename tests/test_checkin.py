from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef import app


class CheckinTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(app, "DB", Path(folder.name) / "test.db"))
        self.client = self.enterContext(TestClient(app.app))
        self.client.post("/stock", json=dict(name="Eggs", amount=6, unit="pieces", kind="grocery"))
        self.drafts = {}
        self.model = self.enterContext(patch.object(app, "generate", return_value={"used": [
            dict(stock_id=1,amount=2), dict(stock_id=99, amount=3)]}))

    def say(self, prompt, previous=None):
        turns = []
        if previous:
            turns = [dict(role="user", content="I made an omelette"), dict(role="assistant", content=previous, draft_id=self.drafts[previous])]
        turns.append(dict(role="user", content=prompt))
        response = self.client.post("/chat", json=dict(messages=turns))
        response.raise_for_status()
        reply = response.json()
        if "draft_id" in reply:
            self.drafts[reply["content"]] = reply["draft_id"]
        return reply["content"]

    def state(self):
        return self.client.get("/kitchen").json()

    def test_unknown_dish_asks_for_amounts(self):
        before = self.state()
        draft = self.say("I made my chicken, so can you update the pantry?")
        self.assertEqual(draft.splitlines()[0], "What did you use for chicken, and how much?")
        self.assertNotIn(self.drafts[draft], draft)
        self.assertNotIn("Eggs", draft)
        self.model.assert_not_called()
        self.assertIn("What amounts", self.say("yes", draft))
        self.assertEqual(before, self.state())
        self.assertIn("leaving 5", self.say("I used one egg", draft))

    def test_log_only(self):
        draft = self.say("I made scrambled eggs")
        self.assertIn("Pantry unchanged", self.say("log only", draft))
        self.assertEqual(self.state()["stock"][0]["amount"], 6)
        self.assertEqual(len(self.state()["history"]), 1)

    def test_edit_and_replay(self):
        before = self.state()
        draft = self.say("I cooked an omelette")
        self.assertIn("leaving 4", draft)
        correction = self.say("Actually, I used 3 eggs", draft)
        self.assertIn("leaving 3", correction)
        self.assertIn("already handled", self.say("yes", draft))
        self.assertEqual(before, self.state())
        self.assertIn("Logged", self.say("yes", correction))
        self.say("yes", correction)
        self.assertEqual(len(self.state()["history"]), 1)
        self.assertEqual(self.state()["stock"][0]["amount"], 3)

    def test_stale(self):
        draft = self.say("I made toast using 1 eggs")
        self.client.delete("/stock/1")
        self.assertIn("Stock changed", self.say("confirm", draft))
        self.assertFalse(self.state()["history"])
        self.model.assert_not_called()

    def test_expired(self):
        draft = self.say("I made toast")
        with patch("ichef.checkin.time.time", return_value=9999999999):
            self.assertIn("expired", self.say("yes", draft))
        self.assertFalse(self.state()["history"])

    def test_cancel(self):
        before = self.state()
        draft = self.say("I made eggs using 2 eggs")
        self.assertIn("Cancelled", self.say("cancel", draft))
        self.assertIn("already handled", self.say("yes", draft))
        self.assertEqual(before, self.state())

    def test_counted_snack_is_persisted_once(self):
        self.client.post("/stock",json=dict(name="Apples",kind="grocery",amount=3,unit="pieces"))
        data = dict(request_id="034bf7b3-7ad3-4e68-9aa9-827ec761f514",messages=[
            dict(role="user",content="I just had an apple, can you update the pantry?")])
        for _ in range(2):
            self.assertIn("2 left",self.client.post("/chat",json=data).json()["content"])
        self.assertEqual(self.state()["stock"][-1]["amount"], 2)
        self.assertEqual(len(self.state()["history"]),1)
        self.assertIn("Nothing changed",self.say("I ate 4 apples, update my pantry"))
        self.assertIn("Nothing changed",self.say("I ate two oranges, update my pantry"))
        self.assertIn("0 left",self.say("I ate two apples, update my pantry"))
        self.assertFalse(self.state()["stock"][-1]["available"])
        self.model.assert_not_called()

    def test_unknown(self):
        self.assertIn("Nothing saved", self.say("I made soup using 2 pears"))
        self.assertFalse(self.state()["history"])

    def test_portion_not_whole_inventory(self):
        self.assertIn("leaving 4", self.say("I made scrambled eggs"))
        self.model.assert_not_called()
        self.model.return_value = {"used": [{"stock_id": 1, "amount": 6}]}
        self.assertIn("What did you use", self.say("I made an omelette"))
        self.assertIn("Nothing saved", self.say("I made eggs using 7 eggs"))
