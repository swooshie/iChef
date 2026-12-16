from datetime import date
from email.message import EmailMessage
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef import app, intake
from ichef.gmail import gmail_scan, receipts


def example(html=False):
    mail = EmailMessage()
    mail["From"] = "store@orders.example.org"
    mail["Subject"] = "Receipt order #12345"
    if html:
        mail.set_content("<table><tr><td>Mint</td><td>Qty: 2</td><td>$3.00</td></tr></table>", subtype="html")
    else:
        mail.set_content("Jamie Example\nOrder date: 11/12/2026\nMint\nQty: 2\n1 x Rice $3.00\nTotal $7.00")
    return mail.as_bytes()


class IntakeTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.enterContext(patch.object(app, "DB", self.path))
        self.client = self.enterContext(TestClient(app.app))

    def say(self, text):
        return self.client.post("/chat", json={"messages":[{"role":"user", "content":text}]})

    def test_manual(self):
        answer = self.say("I brought home 6 blocks of tofu and 12 pears").json()["content"]
        self.assertIn("6 blocks tofu", answer)
        self.assertFalse(self.client.get("/kitchen").json()["stock"])
        self.assertEqual(self.say("confirm 1: 2,2").status_code, 422)
        self.assertEqual(self.say("confirm 1: 0").status_code, 422)
        self.assertEqual(self.say("confirm 1: 2").status_code, 200)
        self.assertEqual(self.say("confirm 1: 2").status_code, 409)
        stock = self.client.get("/kitchen").json()["stock"]
        self.assertEqual([(s["name"], s["amount"]) for s in stock], [("pears", 12)])

    def test_skip(self):
        self.say("add half a bag of flour to my pantry")
        self.say("skip 1")
        self.assertFalse(self.client.get("/groceries").json())
        self.assertFalse(self.client.get("/kitchen").json()["stock"])

    def test_parse(self):
        items, key, match = receipts.parse(example(), "example.org", date.today(), "Jamie Example")
        self.assertEqual(key, "12345")
        self.assertTrue(match)
        self.assertEqual(items[0].acquired, date(2026,11,12))
        self.assertEqual([s.name for s in items], ["Mint", "Rice"])
        self.assertIsNone(receipts.parse(example(), "other.org", date.today()))
        self.assertEqual(receipts.parse(example(True), "example.org", date.today())[0][0].amount, 2)

    def test_substitution_notice(self):
        self.assertFalse(receipts.extract("Bread\n$2.00/LB\nQty: 1", date.today()))
        notice = example().replace(b"orders.example.org", b"orders.walmart.com")
        notice = notice.replace(b"Receipt", b"Order update")
        self.assertIsNone(receipts.parse(notice, "walmart.com", date.today()))

    def test_repeat(self):
        items, key, match = receipts.parse(example(), "example.org", date.today(), "Jamie Example")
        self.assertEqual(intake.propose(self.path, items, "store", key, match), 1)
        self.assertFalse(self.client.get("/kitchen").json()["stock"])
        self.client.post("/groceries/1/review", json=[1])
        self.assertIsNone(intake.propose(self.path, items, "store", key, match))
        self.assertFalse(intake.pending(self.path))

    def test_disconnected(self):
        answer = self.say("Please check my gmails!").json()["content"]
        self.assertEqual(answer.count("not connected"), 2)
        self.assertEqual(self.client.get("/gmail/status").json()["accounts"]["school"], "not connected")

    def test_scan_pages_and_duplicates(self):
        import base64
        from datetime import datetime
        from unittest.mock import Mock
        raw = example().replace(b"orders.example.org", b"orders.walmart.com")
        msg = dict(internalDate="1796765432000", raw=base64.urlsafe_b64encode(raw).decode())
        page1 = dict(messages=[dict(id="abc")], nextPageToken="more")
        page2 = dict(messages=[dict(id="def")])
        with patch.object(gmail_scan, "get", side_effect=[page1,msg,page2,msg,page1,page2]) as fetch:
            self.assertEqual(gmail_scan.scan(self.path, "personal", Mock(), "Jamie Example"), "1 new, 0 unparsed")
            self.assertEqual(gmail_scan.scan(self.path, "personal", Mock()), "0 new, 0 unparsed")
            q = fetch.call_args_list[0].kwargs["q"]
            self.assertIn("from:walmart.com", q)
            self.assertAlmostEqual(datetime.now().timestamp()-int(q.split()[0][6:]), 30*86400, delta=3605)
        self.assertEqual(len(intake.pending(self.path)), 1)
        self.assertEqual(intake.pending(self.path)[0]["name_match"], 1)

    def test_school_independent(self):
        from requests.exceptions import Timeout
        for account in gmail_scan.STORES:
            (self.path.parent / f"token-{account}.json").touch()
        with (
            patch.object(gmail_scan.Credentials, "from_authorized_user_file"),
            patch.object(gmail_scan, "AuthorizedSession"),
            patch.object(gmail_scan, "save_token"),
            patch.object(gmail_scan, "scan", side_effect=[Timeout(), "1 new, 0 unparsed"]),
        ):
            result = gmail_scan.check(self.path)
        self.assertIn("failed", result["personal"])
        self.assertIn("1 new", result["school"])
