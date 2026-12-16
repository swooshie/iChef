from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from ichef import app
from ichef.kitchen import meal_question


class MemoryTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(app, "DB", Path(folder.name) / "memory.db"))
        self.c = self.enterContext(TestClient(app.app))
        self.box = dict(name="Paprika", kind="spice", amount=5, unit="spoons", capacity=10)
        self.use = dict(stock_id=1, amount=3, unit="spoons")
        self.recipe = dict(dish="Soup", ingredients=["paprika"], method="Stir", taste_notes="Less salt")
        self.meal = dict(dish="Soup", used=[self.use], recipe=self.recipe,
                         remaining=dict(name="Soup", kind="leftover", description="half bowl"))

    def state(self):
        return self.c.get("/kitchen").json()

    def test_confirm_once_and_warn(self):
        self.c.post("/stock", json=self.box)
        before = self.state()
        preview = self.c.post("/meals", json=self.meal).json()
        self.assertFalse(preview["saved"])
        self.assertEqual(preview["balances"], {"1": 2})
        self.assertEqual(before, self.state())
        self.assertTrue(self.c.post("/meals?confirm=true", json=self.meal).json()["saved"])
        state = self.state()
        self.assertEqual(state["recipes"], [self.recipe])
        self.assertEqual(state["stock"][0]["amount"], 2)
        self.assertEqual(state["stock"][1]["kind"], "leftover")
        self.assertEqual(len(state["history"]), 1)
        self.assertIn("Paprika", state["warnings"][0])

    def test_atomic_failure(self):
        self.c.post("/stock", json=self.box)
        before = self.state()
        for bad in (self.use, dict(self.use, unit="grams"), dict(self.use, stock_id=9)):
            meal = dict(self.meal, used=[self.use, bad])
            self.assertIn(self.c.post("/meals?confirm=true", json=meal).status_code, (404, 409))
            self.assertEqual(before, self.state())

    def test_unknown_and_packets(self):
        self.c.post("/stock", json=dict(kind="spice", name="Mint", available=False))
        self.c.post("/stock", json=dict(kind="packet", name="Mix", amount=1, unit="bag"))
        self.assertFalse(self.state()["warnings"])
        use = dict(stock_id=2, amount=1, unit="bag")
        self.c.post("/meals?confirm=true", json=dict(dish="Mix", used=[use]))
        self.assertFalse(self.state()["stock"][1]["available"])
        self.assertEqual(self.c.delete("/stock/2").status_code, 200)
        self.assertEqual(self.c.put("/stock/1", json=self.box).status_code, 200)
        self.assertEqual(len(self.state()["stock"]), 1)

    def test_takeout(self):
        meal = dict(source="takeout", dish="Pizza",
                    remaining=dict(name="Pizza", kind="takeout", amount=2, unit="slices"))
        self.c.post("/meals?confirm=true", json=meal)
        self.assertEqual(self.state()["stock"][0]["amount"], 2)
        self.assertEqual(self.state()["history"][0]["source"], "takeout")

    def test_profile_override(self):
        profile = dict(preferences="Simple", weekly={"Monday": "office"},
                       overrides={"2026-12-21": "gym"})
        self.assertEqual(self.c.put("/profile", json=profile).status_code, 200)
        self.assertEqual(self.c.get("/kitchen?day=2026-12-21").json()["routine"], "gym")
        self.assertEqual(self.c.get("/kitchen?day=2026-12-28").json()["routine"], "office")

    def test_recipe_edit(self):
        self.c.put("/recipe", json=self.recipe)
        self.assertFalse(self.state()["recipes"])
        for method in ("Mix", "Stir"):
            self.c.put("/recipe?confirm=true", json=dict(self.recipe, method=method))
        self.assertEqual(self.state()["recipes"], [self.recipe])

    def test_meal_prompt(self):
        for h, food in [(8,"Breakfast"),(11,"Brunch"),(13,"Lunch"),(16,"Snacks"),(20,"Dinner")]:
            self.assertIn("Thinking " + food.lower(), meal_question("What should I cook?", h))
        self.assertIsNone(meal_question("What should I cook for lunch?", 7))
        request = dict(messages=[dict(role="user", content="What should I cook?")])
        answer = self.c.post("/chat", json=request).json()["content"].lower()
        self.assertIn("brunch", answer)
        self.assertIn("snacks", answer)

    def test_bad_amount(self):
        for changes in [dict(amount=-2), dict(capacity=1), dict(unit=None), dict(available=False)]:
            self.assertEqual(self.c.post("/stock", json=dict(self.box, **changes)).status_code, 422)
