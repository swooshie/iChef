"""Grocery proposals stay outside the pantry until a selection is confirmed."""
from contextlib import contextmanager
import json
import re
from uuid import uuid4

from fastapi import HTTPException

from ichef.kitchen import Stock, insert_stock, kitchen


@contextmanager
def inbox(path):
    with kitchen(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT UNIQUE,
            source TEXT, items TEXT, name_match INTEGER, reviewed INTEGER DEFAULT 0)""")
        yield db


def propose(path, items, source="manual", key=None, match=None):
    with inbox(path) as db:
        result = db.execute(
            "INSERT OR IGNORE INTO proposals(fingerprint,source,items,name_match) VALUES (?,?,?,?)",
            (key or uuid4().hex, source, json.dumps([s.model_dump(mode="json") for s in items]), match))
        return result.lastrowid if result.rowcount else None


def pending(path):
    with inbox(path) as db:
        return [dict(id=i, source=source, items=json.loads(items), name_match=match)
                for i, source, items, match in db.execute(
                    "SELECT id,source,items,name_match FROM proposals WHERE reviewed=0 ORDER BY id")]


def review(path, key, selected):
    with inbox(path) as db:
        row = db.execute("SELECT items FROM proposals WHERE id=? AND reviewed=0", (key,)).fetchone()
        if not row:
            raise HTTPException(409, "No pending proposal with that ID.")
        items = json.loads(row[0])
        if len(set(selected)) != len(selected) or any(n < 1 or n > len(items) for n in selected):
            raise HTTPException(422, "Choose each line once, starting from 1.")
        ids = [insert_stock(db, Stock.model_validate(items[n-1])) for n in selected]
        db.execute("UPDATE proposals SET reviewed=1, items='[]', name_match=NULL WHERE id=?", (key,))
        return ids


def parse_item(line):
    line = line.strip().strip(".")
    match = re.fullmatch(r"(\d+(?:\.\d+)?|half|a|an)\s+(.+)", line, re.I)
    if not match:
        return Stock(name=line, kind="grocery")
    number, name = match.groups()
    amount = {"half": .5, "a": 1, "an": 1}.get(number.lower(), number)
    unit = "pieces"
    parts = re.split(r"\s+of\s+", name, maxsplit=1, flags=re.I)
    if len(parts) == 2:
        unit, name = parts
        unit = re.sub(r"^an? ", "", unit, flags=re.I)
    else:
        measure = re.match(r"(kg|g|lb|lbs|oz|ml|l|bags?|boxes|packets?|packs?|blocks?)\s+(.+)", name, re.I)
        if measure:
            unit, name = measure.groups()
    return Stock(name=name, kind="grocery", amount=amount, unit=unit)


def summary(entry):
    lines = []
    for i, item in enumerate(entry["items"], 1):
        qty = f"{item['amount']:g} {item['unit']} " if item["amount"] else ""
        lines.append(f"{i}. {qty}{item['name']}")
    key = entry["id"]
    hint = " Name found." if entry.get("name_match") else ""
    return (f"Review #{key} ({entry['source']}){hint}\n" + "\n".join(lines) +
            f"\nWhich are yours? Reply 'confirm {key}: 1' with comma-separated line numbers, "
            f"or 'skip {key}'.")


def command(path, text):
    text = text.strip().rstrip(".!?")
    select = re.fullmatch(r"confirm\s+#?(\d{1,12}):\s*(\d{1,5}(?:\s*,\s*\d{1,5})*)", text, re.I)
    skip = re.fullmatch(r"skip\s+#?(\d{1,12})", text, re.I)
    if select or skip:
        selected = [int(n) for n in select[2].split(",")] if select else []
        ids = review(path, int((select or skip)[1]), selected)
        return f"Added {len(ids)} pantry entries." if ids else "Skipped that batch."
    add = re.fullmatch(r"(?:please )?(?:add |i (?:bought|brought home|picked up) )(.+?)(?: to (?:my |the )?(?:inventory|pantry))?", text, re.I)
    if add:
        try:
            items = [parse_item(s) for s in re.split(r",\s*(?:and )?|\s+and\s+", add[1], flags=re.I)]
        except ValueError:
            return "Please give a short list like 'add 2 apples, 1 bag of rice'."
        key = propose(path, items)
        return summary(dict(id=key, source="manual", items=[s.model_dump() for s in items]))
    if text.lower() in ("review groceries", "pending groceries"):
        entries = pending(path)
        return summary(entries[0]) if entries else "No groceries waiting for review."
