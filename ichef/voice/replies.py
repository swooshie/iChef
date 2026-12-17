"""Keep the full planner reply visible, with a shorter spoken version."""
import re


def duration(match):
    unit = {"min": "minute", "hr": "hour", "sec": "second"}[match[2].lower()]
    return match[1] + " " + unit + ("" if match[1] == "1" else "s")


def phrases(text):
    # Play the first sentence while the next one renders locally.
    return re.split(r"(?<=[.!?])\s+", spoken(text).strip())


def spoken(text):
    text = re.sub(r"\b(\d+)\s*(min|hr|sec)s?\b(?:\s+\2s?\b)*", duration, text, flags=re.I)
    lines = text.strip().splitlines()
    if lines[0].startswith("You've seen all the matches."):
        return "You've seen all the matches. Want to try a different meal?"
    first = next((s for s in lines if s.startswith("Top pick - ")), None)
    if first is None:
        if text.startswith("I couldn't match") and "\nPlan ahead - " in text:
            return lines[0] + " I've listed ideas to plan ahead below."
        return lines[0].strip()
    # Timing can include nested parentheses for soaking and thawing.
    title, _, _ = first.removeprefix("Top pick - ").rpartition(" - ")
    dish, _, detail = title.partition(" (")
    if not dish:
        return "I've put my suggestions below."
    detail = detail.removesuffix(")")
    parts = [f"I'd go with {dish}."]
    low = detail.endswith(", check low stock")
    detail = detail.removesuffix(", check low stock")
    if detail.startswith("about "):
        parts.append(f"It takes {detail}.")
    elif " + prep and cook " in detail:
        step, times = detail.split(" + prep and cook ", 1)
        action, _, wait = step.rpartition(" (")
        wait = wait.rstrip(")")
        if wait == "duration unknown":
            parts.append(f"{action}. The wait time is unknown.")
        else:
            parts.append(f"{action} for {wait}.")
        active, _, total = times.partition(", total ")
        if total and total != "unknown":
            parts.append(f"Allow {total} in total.")
        elif active.startswith("about "):
            parts.append(f"Cooking takes {active}.")
    elif detail:
        parts.append(detail + ".")
    if low:
        parts.append("Check your supplies first. You're running low.")
    if any(line.startswith(("Alternative ", "Plan ahead - ")) for line in lines):
        parts.append("The other options are below.")
    return " ".join(parts)
