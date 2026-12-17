"""Build fresh meal cards locally. No scheduled inventory changes."""
from collections import Counter
from datetime import date, datetime, timedelta
import re

from ichef import kitchen, planner
from ichef.methods import recipe_card

SLOTS = ("breakfast", "lunch", "dinner")


def choose(db, prompt, previous, day, today):
    """Recognize a decision about a displayed dish, never a consumption event."""
    match = re.fullmatch(
        r"(?:ok(?:ay)?[, ]+)?(?:(?:i(?:'m| am) (?:gonna|going to)|i(?:'ll| will)) "
        r"(?:make|cook|have|take|try|go with)|i(?:'m| am) (?:making|going with)|let's (?:make|do|go with)) "
        r"(?:a |an |the )?(.+?)(?: for (?:breakfast|lunch|dinner))?(?: tomorrow| today)?[.! ]*",
        prompt.replace("’", "'"), re.I)
    if not match:
        return
    names = re.findall(r"^(?:Top pick|Alternative [12]) - (.*?) \(", previous.content, re.M)
    label = match[1].casefold()
    index = {"first one":0, "top pick":0, "second one":1, "third one":2}.get(label)
    dish = names[index] if index is not None and index < len(names) else next(
        (n for n in names if n.casefold() == label), None)
    if not dish:
        return
    context = previous.meal_context
    if context and context.slot in SLOTS and day in (today, today + timedelta(days=1)):
        options = planner.candidates(kitchen.snapshot(db, day, for_chat=True), context.slot, "")
        if not any(o.dish == dish for o in options):
            return f"Let's check the ingredients for {dish} again before planning it."
        db.execute("INSERT OR REPLACE INTO meal_choices VALUES (?,?,?)",
                   (day.isoformat(), context.slot, dish))
        when = "tomorrow's" if day != today else "today's"
        return f"{dish} it is! I've put it on {when} {context.slot} plan."
    return f"{dish} it is! Enjoy :)"


def observe(db, text, today):
    # Store only a dated category, never the conversation.
    if "?" in text or re.search(r"\b(if|might|maybe|not|isn't|won't|yesterday|could)\b", text, re.I):
        return
    cue = re.search(r"\b(?:i(?:'m| am| will|’m|'ll)? |today |tomorrow )"
                    r"(?:am |will be |have |going to |working |work |at |in |the |to |from |go |heading |hitting )*"
                    r"(office|gym|wfh|home office|home)\b", text, re.I)
    if not cue:
        return
    kind = cue[1].lower()
    if kind == "home" and not re.search(r"work(?:ing)? from home", text, re.I):
        return
    kind = "WFH" if kind in ("home", "home office", "wfh") else kind
    target = today + timedelta(days=int("tomorrow" in text.lower()))
    db.execute("INSERT OR REPLACE INTO routine_events VALUES (?,?,?)",
               (target.isoformat(), "gym" if kind == "gym" else "work", kind))
    return kind, target


def routine(db, day, fallback):
    rows = db.execute("SELECT day,kind,value FROM routine_events WHERE day BETWEEN ? AND ?",
                      ((day - timedelta(days=56)).isoformat(), day.isoformat())).fetchall()
    actual = [value for stamp, _, value in rows if stamp == day.isoformat()]
    if actual:
        return " / ".join(actual)
    if fallback:
        return fallback
    counts = Counter(value for stamp, _, value in rows if date.fromisoformat(stamp).weekday() == day.weekday())
    if counts:
        value, count = counts.most_common(1)[0]
        if count >= 2 and count > sum(counts.values()) / 2:
            return "Usually " + value + " (estimate)"
    return ""


def build(db, day, evening):
    ctx = kitchen.snapshot(db, day)
    schedule = routine(db, day, ctx["routine"])
    busy = bool(re.search(r"\b(?:office|gym|busy|commute)\b", schedule, re.I))
    habits = {slot: Counter() for slot in SLOTS}
    for meal in ctx["history"]:
        stamp = datetime.fromisoformat(meal["logged"])
        if 0 < (day - stamp.date()).days <= 56 and meal["source"] == "cooked":
            slot = "breakfast" if stamp.hour < 11 else "lunch" if stamp.hour < 16 else "dinner"
            habits[slot][meal["dish"].casefold()] += 1
    ctx["history"] = [m["dish"].casefold() for m in ctx["history"][:5]]
    low = {s["name"] for s in ctx["stock"] if s["available"] and planner.low(s)}
    soon = {s["name"] for s in ctx["stock"] if planner.usable(s, day) and s.get("best_by")
            and date.fromisoformat(s["best_by"]) <= day + timedelta(days=2)}
    cards, missing, chosen = [], [], set()
    decisions = dict(db.execute("SELECT slot,dish FROM meal_choices WHERE day=?", (day.isoformat(),)))
    for slot in SLOTS[:1] if evening else SLOTS:
        options = planner.candidates(ctx, slot, "")
        def rank(o):
            return (o.dish in chosen, bool(low.intersection(o.ingredients)),
                    busy and (o.minutes is None or o.minutes > 20),
                    o.dish.casefold() in ctx["history"], not soon.intersection(o.ingredients),
                    -habits[slot][o.dish.casefold()])
        options.sort(key=rank)
        if slot == "breakfast":
            quick = [o for o in options if not o.step]
            prep = [o for o in options if o.step and o.wait and o.wait <= 540]
            picks = (prep[:1] + quick[:2]) if evening else (quick[:2] + prep[:1])
        else:
            picks = options[:1]
        selected = next((o for o in options if o.dish == decisions.get(slot)), None)
        if selected:
            picks = [selected] + [o for o in picks if o != selected][:2 if slot == "breakfast" else 0]
        if not picks:
            missing.append(slot)
        for i, item in enumerate(picks):
            label = slot.capitalize() if not i else "Alternative"
            if slot == "breakfast" and item.step:
                label = "Prep tonight" if evening else "If prepped last night"
            if item == selected:
                label = "Your pick / " + label
            cards.append(dict(recipe_card(item, ctx, planner.timing(item)), label=label))
            chosen.add(item.dish)
    return dict(day=day, evening=evening, routine=schedule, cards=cards, missing=missing,
                low=sorted(low), soon=sorted(soon))


def briefings(db, today):
    return [build(db, today, False), build(db, today + timedelta(days=1), True)]
