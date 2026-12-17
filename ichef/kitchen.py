"""Local kitchen records. Only explicit API requests can change stock."""
from contextlib import closing, contextmanager
from datetime import date, datetime
from decimal import Decimal
import json
import re
import sqlite3
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Amount = Annotated[float, Field(ge=1e-9, le=1e9, allow_inf_nan=False)]
Day = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Profile(Record):
    preferences: Text
    weekly: dict[Day, Text] = Field(default_factory=dict)
    overrides: dict[date, Text] = Field(default_factory=dict)


class Stock(Record):
    name: Name
    kind: Literal["grocery", "spice", "packet", "leftover", "takeout"]
    amount: Amount | None = None
    unit: Name | None = None
    description: Name | None = None
    available: bool = True
    capacity: Amount | None = None
    acquired: date = Field(default_factory=date.today)
    best_by: date | None = None

    @model_validator(mode="after")
    def check(self):
        if (self.amount is None) != (self.unit is None):
            raise ValueError("Give both amount and unit, or leave both blank.")
        if self.capacity and (not self.amount or self.amount > self.capacity):
            raise ValueError("Capacity needs an amount in the same unit within the box size.")
        if not self.available and self.amount:
            raise ValueError("Unavailable stock cannot have a remaining amount.")
        return self


class Recipe(Record):
    dish: Name
    ingredients: list[Name] = Field(min_length=1)
    method: Text
    taste_notes: Text | None = None
    cook_minutes: int | None = Field(default=None, gt=0)
    advance_step: Name | None = None
    advance_minutes: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_timing(self):
        if self.advance_minutes and not self.advance_step:
            raise ValueError("Describe the advance step for this duration.")
        return self


class Use(Record):
    stock_id: int = Field(gt=0)
    amount: Amount
    unit: Name


class Meal(Record):
    dish: Name
    source: Literal["cooked", "takeout", "leftover", "snack"] = "cooked"
    used: list[Use] = Field(default_factory=list)
    remaining: Stock | None = None
    recipe: Recipe | None = None

    @model_validator(mode="after")
    def check(self):
        if self.remaining and self.remaining.kind not in ("leftover", "takeout"):
            raise ValueError("Remaining food must be leftover or takeout.")
        if self.recipe and self.recipe.dish.casefold() != self.dish.casefold():
            raise ValueError("Recipe must match the meal.")
        return self


@contextmanager
def kitchen(path):
    path.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS routine_events (day TEXT, kind TEXT, value TEXT, PRIMARY KEY(day,kind));
            CREATE TABLE IF NOT EXISTS meal_choices (day TEXT, slot TEXT, dish TEXT, PRIMARY KEY(day,slot));
            CREATE TABLE IF NOT EXISTS push_devices (endpoint TEXT PRIMARY KEY, body TEXT, last_sent TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS stock (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS recipes (dish TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS meals (id INTEGER PRIMARY KEY, logged TEXT, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS meal_drafts (
                code TEXT PRIMARY KEY, body TEXT NOT NULL, expires INTEGER NOT NULL);
        """)
        db.execute("BEGIN IMMEDIATE")
        yield db


def insert_stock(db, item):
    return db.execute("INSERT INTO stock(body) VALUES (?)", (item.model_dump_json(),)).lastrowid


def save_recipe(db, recipe):
    db.execute("INSERT OR REPLACE INTO recipes VALUES (?,?)",
               (recipe.dish.casefold(), recipe.model_dump_json(exclude_none=True)))


def log_meal(db, meal, confirm):
    changes = {}
    for use in meal.used:
        row = db.execute("SELECT body FROM stock WHERE id=?", (use.stock_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown stock ID.")
        item = Stock.model_validate_json(row[0])
        if not item.amount or item.unit.casefold() != use.unit.casefold():
            raise HTTPException(409, "Check quantity and use the stored unit for " + item.name)
        balance = changes.get(use.stock_id, item.amount)
        left = float(Decimal(str(balance)) - Decimal(str(use.amount)))
        if left < 0:
            raise HTTPException(409, "Insufficient stock for " + item.name)
        changes[use.stock_id] = left
        if confirm:
            item.amount = left or None
            if not left:
                item.unit = item.capacity = None
                item.available = False
            db.execute("UPDATE stock SET body=? WHERE id=?", (item.model_dump_json(), use.stock_id))
    result = {"saved": confirm, "meal": meal, "balances": changes}
    if confirm:
        if meal.recipe:
            save_recipe(db, meal.recipe)
        if meal.remaining:
            result["new_stock_id"] = insert_stock(db, meal.remaining)
        result["meal_id"] = db.execute("INSERT INTO meals(logged,body) VALUES (?,?)",
            (datetime.now().astimezone().isoformat(), meal.model_dump_json())).lastrowid
    return result


def snapshot(db, day, for_chat=False):
    row = db.execute("SELECT body FROM profile WHERE id=1").fetchone()
    profile = json.loads(row[0]) if row else {}
    routine = profile.get("overrides", {}).get(day.isoformat(),
        profile.get("weekly", {}).get(DAYS[day.weekday()]))
    stock, warnings = [], []
    for key, body in db.execute("SELECT id,body FROM stock ORDER BY id"):
        item = json.loads(body)
        stock.append(dict(item, stock_id=key))
        if item["capacity"] and item["amount"] <= item["capacity"] * .2:
            warnings.append(f"{item['name']} may be running low ({item['amount']:g} {item['unit']}).")
    recipes = [json.loads(r[0]) for r in db.execute("SELECT body FROM recipes")]
    history = [dict(json.loads(body), logged=stamp, meal_id=key)
               for key, stamp, body in db.execute("SELECT id,logged,body FROM meals ORDER BY id DESC"
                                                  + (" LIMIT 5" if for_chat else ""))]
    if for_chat:
        profile = profile.get("preferences")
        history = [m["dish"] for m in history]
        stock = [{k:v for k,v in s.items() if v is not None} for s in stock]
    return dict(profile=profile, date=day, routine=routine, stock=stock, warnings=warnings,
                recipes=recipes, history=history)


DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def meal_question(prompt, hour):
    if re.search(r"\b(breakfast|lunch|brunch|snacks?|dinner|supper|desserts?|something sweet|sweet treats?)\b", prompt, re.I):
        return None
    if not re.search(r"what (?:should|shall|can|could|do) (?:i|we) (?:cook|eat|make|prepare)\b|meal ideas|(?:suggest|recommend|plan) (?:me )?(?:a )?meal\b", prompt, re.I):
        return None
    first = ("breakfast" if hour < 10 else "brunch" if hour < 12 else "lunch"
             if hour < 15 else "snacks" if hour < 18 else "dinner")
    choices = [first] + [x for x in ("breakfast", "brunch", "lunch", "snacks", "dinner") if x != first]
    return f"Thinking {first}? Or would you prefer " + ", ".join(choices[1:-1]) + " or " + choices[-1] + "?"
