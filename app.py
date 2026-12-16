from contextlib import closing
from pathlib import Path
import sqlite3
import json
import re
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, StringConstraints

app = FastAPI(title="iChef")
DB = Path(__file__).parent / "data" / "ichef.sqlite3"
MODEL = "qwen3:4b"
SYSTEM = (
    "You are iChef, a friendly, casual cooking assistant. Answer briefly in English. "
    "Use ASCII emoticons only, no emoji. You cannot see or update a pantry yet. "
    "Use ingredients the user mentions and flag assumptions. "
    "Return JSON with a single answer field containing a direct reply in up to 80 words. /no_think"
)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Conversation(BaseModel):
    messages: list[Turn] = Field(min_length=1, max_length=9)


def model_name():
    DB.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("INSERT OR IGNORE INTO settings VALUES ('model', ?)", (MODEL,))
        return db.execute("SELECT value FROM settings WHERE key='model'").fetchone()[0]


@app.get("/")
def home():
    return {"app": "iChef", "model": model_name(), "try_chat": "/docs"}


@app.post("/chat")
def chat(conversation: Conversation):
    turns = conversation.messages
    if len(turns) % 2 == 0 or any(
        turn.role != ("user" if i % 2 == 0 else "assistant")
        for i, turn in enumerate(turns)
    ):
        raise HTTPException(422, "Alternate user and assistant turns, starting and ending with user.")
    model = model_name()
    payload = {
        "model": model,
        "stream": False,
        "think": False,
        "format": {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
        },
        "messages": [{"role": "system", "content": SYSTEM}] + [t.model_dump() for t in turns],
        "options": {"num_predict": 512, "temperature": 0.3},
    }
    try:
        with httpx.Client(trust_env=False, timeout=httpx.Timeout(300, connect=3)) as client:
            response = client.post("http://127.0.0.1:11434/api/chat", json=payload)
        if response.status_code == 404:
            raise HTTPException(503, f"Install the local model with ollama pull {model}")
        response.raise_for_status()
        reply = json.loads(response.json()["message"]["content"])["answer"]
        if not isinstance(reply, str):
            raise ValueError
        # Preserve ingredient names, fractions and temperature units.
        reply = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u20E3]", "", reply).strip()
        if not reply:
            raise ValueError
    except httpx.ReadTimeout:
        raise HTTPException(504, "Ollama is taking too long. Retry after the model warms up.")
    except httpx.RequestError:
        raise HTTPException(503, "Check that Ollama is running locally and try again.")
    except (httpx.HTTPStatusError, KeyError, TypeError, ValueError):
        raise HTTPException(502, "Ollama did not return a usable answer.")
    return {"role": "assistant", "content": reply}
