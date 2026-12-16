"""Local Gmail receipt scanner. Run login interactively, scan unattended."""
import argparse
import base64
from datetime import datetime, timedelta
from hashlib import sha256
import json
import sys
from pathlib import Path
from uuid import uuid4

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from requests.exceptions import RequestException

import intake
import receipts

DB = Path(__file__).parent / "data" / "ichef.sqlite3"
SCOPE = ["https://www.googleapis.com/auth/gmail.readonly"]
API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
STORES = {"personal": ("Walmart", "walmart.com"), "school": ("Weee!", "sayweee.com")}


def save_token(path, credentials):
    temporary = path.with_suffix("." + uuid4().hex + ".tmp")
    temporary.write_text(credentials.to_json(), encoding="utf8")
    temporary.replace(path)


def login(account):
    client = DB.parent.parent / "secret" / "credentials.json"
    if not client.exists():
        client = DB.parent / "credentials.json"
    if not client.exists():
        raise SystemExit("Missing secret/credentials.json. See README.md for Google setup.")
    config = json.loads(client.read_text(encoding="utf-8-sig"))
    installed = config["installed"]
    if (installed["auth_uri"] != "https://accounts.google.com/o/oauth2/auth" or
            installed["token_uri"] != "https://oauth2.googleapis.com/token"):
        raise SystemExit("Expected a Google desktop OAuth client.")
    flow = InstalledAppFlow.from_client_config(config, SCOPE)
    creds = flow.run_local_server(host="127.0.0.1", port=0, prompt="select_account consent",
                                  timeout_seconds=300, authorization_prompt_message="Choose your Gmail account.")
    if not creds.refresh_token:
        raise SystemExit("No refresh token. Please reconnect.")
    save_token(DB.parent / f"token-{account}.json", creds)


def fingerprint(text):
    return sha256(text.encode()).hexdigest()


def get(session, url, **params):
    response = session.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def scan(path, account, session, owner=""):
    store, domain = STORES[account]
    cutoff = int((datetime.now() - timedelta(days=30)).timestamp())
    query = f"after:{cutoff} from:{domain} {{subject:receipt subject:order subject:delivered subject:delivery}}"
    with intake.inbox(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS imported (message TEXT PRIMARY KEY)")
        known = {r[0] for r in db.execute("SELECT message FROM imported")}
    page = None
    added = unmatched = 0
    while True:
        batch = get(session, API, q=query, pageToken=page, maxResults=100)
        for row in batch.get("messages", []):
            mid = row["id"]
            key = fingerprint(account + ":" + mid)
            if key in known:
                continue
            message = get(session, API + "/" + mid, format="raw")
            received = datetime.fromtimestamp(int(message["internalDate"]) / 1000).date()
            raw = base64.urlsafe_b64decode(message["raw"] + "===")
            result = receipts.parse(raw, domain, received, owner)
            if not result:
                unmatched += 1
                continue
            items, order, match = result
            identity = fingerprint(store + ":" + order) if order else key
            added += int(bool(intake.propose(path, items, store, identity, match)))
            with intake.inbox(path) as db:
                db.execute("INSERT OR IGNORE INTO imported VALUES (?)", (key,))
            known.add(key)
        page = batch.get("nextPageToken")
        if not page:
            break
    return f"{added} new, {unmatched} unparsed"


def check(path):
    statuses = {}
    owner_path = path.parent / "owner.txt"
    owner = owner_path.read_text(encoding="utf-8-sig").strip() if owner_path.exists() else ""
    for account in STORES:
        token = path.parent / f"token-{account}.json"
        if not token.exists():
            statuses[account] = "not connected"
            continue
        try:
            creds = Credentials.from_authorized_user_file(str(token), SCOPE)
            with AuthorizedSession(creds) as session:
                statuses[account] = scan(path, account, session, owner)
            save_token(token, creds)
        except (GoogleAuthError, RequestException, ValueError, OSError, KeyError, LookupError):
            statuses[account] = "check failed, retry or reconnect"
    with intake.inbox(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS last_scan (id INTEGER PRIMARY KEY, body TEXT)")
        db.execute("INSERT OR REPLACE INTO last_scan VALUES (1,?)",
                   (json.dumps(dict(time=datetime.now().astimezone().isoformat(), accounts=statuses)),))
    return statuses


def status(path):
    with intake.inbox(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS last_scan (id INTEGER PRIMARY KEY, body TEXT)")
        row = db.execute("SELECT body FROM last_scan WHERE id=1").fetchone()
        return json.loads(row[0]) if row else {}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["scan", *STORES])
    action = parser.parse_args().action
    if action == "scan":
        result = check(DB)
        if sys.stdout is not None:
            print(result)
        if any("failed" in s for s in result.values()) or all(s == "not connected" for s in result.values()):
            raise SystemExit(1)
    else:
        login(action)
