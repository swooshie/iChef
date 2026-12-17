from datetime import date
from unittest import TestCase
from unittest.mock import Mock

from fastapi import HTTPException

from ichef.app import Turn
from ichef.planner import candidates, plan, previous_picks, request_for


def stock(name, **changes):
    return dict({"name": name, "available": True, "kind": "grocery"}, **changes)


class PlannerTests(TestCase):
    def test_desserts(self):
        for text in ("Dessert?", "What should I make for dessert?", "Something sweet"):
            self.assertEqual(request_for([Turn(role="user", content=text)])[0], "dessert")
        self.ctx["stock"].extend([stock("Banana"), stock("Chocolate milk", description="unconfirmed"),
                                  stock("Curry", kind="leftover")])
        self.assertEqual([o.dish for o in candidates(self.ctx, "dessert", "")], ["Banana milkshake"])

    def test_menu_methods(self):
        from ichef.methods import STEPS
        from ichef.planner import MENU
        self.assertEqual({dish for _,_,dish,_ in MENU}, set(STEPS))

    def setUp(self):
        self.ctx = dict(date=date(2026, 1, 1), stock=[stock("Bread"), stock("Eggs"),
                        stock("Butter"), stock("Milk")], recipes=[], history=[],
                        profile="Quick meals", routine="Office")

    def test_ranking(self):
        rank = Mock(return_value={"picks": [3, 2, 1], "extra": "invented ingredient"})
        answer = plan(self.ctx, "breakfast", "breakfast", rank)
        self.assertIn("Top pick - French toast", answer)
        self.assertEqual(answer.count("Alternative"), 2)
        self.assertNotIn("invented", answer)
        self.assertIn("Office", rank.call_args.args[0])

    def test_invalid_then_retry(self):
        rank = Mock(side_effect=[{"picks": [1, 99, 1]}, {"picks": [2, 3, 1]}])
        self.assertIn("Top pick - Egg toast", plan(self.ctx, "breakfast", "", rank))
        self.assertEqual(rank.call_count, 2)

    def test_variety_and_feedback(self):
        rank = Mock(return_value={"picks": [1, 2, 3]})
        answer = plan(self.ctx, "breakfast", "breakfast", rank)
        self.assertIn("Boiled eggs", answer)
        turns = [Turn(role="user", content="Breakfast"),
                 Turn(role="assistant", content=answer),
                 Turn(role="user", content="Something else")]
        skip = previous_picks(turns)
        self.assertEqual(len(skip), 3)
        other = plan(self.ctx, "breakfast", "breakfast", rank, skip)
        for name in skip:
            self.assertNotIn(name, other)

    def test_low_supply(self):
        self.ctx["stock"][1]["description"] = "Almost finished"
        answer = plan(self.ctx, "lunch", "", Mock(return_value={"picks": [1, 2, 3]}))
        self.assertIn("check low stock", answer)

    def test_invalid_fallback(self):
        for bad in [[True,2,3], [1,2,2], "wrong", [-1,2,3], [1]]:
            rank = Mock(return_value={"picks":bad})
            self.assertIn("pantry order", plan(self.ctx,"breakfast","",rank))
            self.assertEqual(rank.call_count, 2)

    def test_offline(self):
        rank = Mock(side_effect=HTTPException(503))
        self.assertIn("pantry order", plan(self.ctx, "breakfast", "", rank))
        rank.assert_called_once()

    def test_no_stock(self):
        self.ctx["stock"] = [stock("Bread",available=False),stock("Butter",best_by="2025-12-31"),
                             stock("Eggs",description="Reserved for someone")]
        rank = Mock()
        self.assertIn("couldn't match", plan(self.ctx, "lunch", "", rank))
        rank.assert_not_called()

    def test_time_exclusion_and_short_list(self):
        answer = plan(self.ctx, "breakfast", "10 minutes without eggs", Mock())
        self.assertIn("Butter toast", answer)
        self.assertNotIn("Alternative", answer)

    def test_saved_and_recent(self):
        self.ctx["recipes"] = [dict(dish="My toast", ingredients=["Bread"]),
                               dict(dish="Missing", ingredients=["Mango"])]
        self.ctx["history"] = ["Butter toast"]
        items = candidates(self.ctx, "breakfast", "")
        self.assertEqual(items[0].dish, "My toast")
        self.assertEqual(items[-1].dish, "Butter toast")
        self.assertNotIn("Missing", [item.dish for item in items])

    def test_followup(self):
        turns = [Turn(role="user",content="What should I cook in 10 minutes?"),
                 Turn(role="assistant",content="Thinking lunch? Or would you prefer dinner?"),
                 Turn(role="user",content="Dinner")]
        slot, prompt = request_for(turns)
        self.assertEqual(slot, "dinner")
        self.assertIn("10 minutes", prompt)
        self.assertIsNone(request_for([Turn(role="user",content="I cooked dinner")]))

    def test_soak_time(self):
        self.ctx["stock"] = [stock(n) for n in ["Green moong dal","Rice","Turmeric","Oil"]]
        answer = plan(self.ctx, "dinner", "45 minutes", Mock())
        self.assertIn("Plan ahead", answer)
        self.assertIn("4 hr 40 min", answer)
        self.assertNotIn("Top pick", answer)
        ready = plan(self.ctx, "dinner", "45 minutes, already soaked", Mock())
        self.assertIn("Top pick", ready)
        self.assertNotIn("4 hr", ready)

    def test_frozen_wait(self):
        self.ctx["stock"] = [stock(n) for n in ["Frozen shrimp","Broccoli","Oil"]]
        answer = plan(self.ctx, "dinner", "30 minutes", Mock())
        self.assertIn("thawing", answer)
        self.assertIn("total unknown", answer)
        self.assertNotIn("Top pick", answer)
        self.assertIn("Top pick", plan(self.ctx,"dinner","already thawed, 30 minutes",Mock()))

    def test_saved_wait(self):
        self.ctx["recipes"] = [dict(dish="Toast pudding", ingredients=["Bread"],
                                    advance_step="Soak bread", advance_minutes=30, cook_minutes=15)]
        answer = plan(self.ctx, "breakfast", "20 min", Mock(return_value={"picks":[1,2,3]}))
        self.assertIn("total 45 min", answer)
        self.assertIn("Plan ahead - Toast pudding", answer)
