"""Send only a generic reminder to enrolled iPhones."""
import base64
from datetime import datetime
import json
import re
import sys

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from pydantic import BaseModel, Field, field_validator
from pywebpush import Vapid, WebPushException, webpush

from ichef import kitchen
from ichef.paths import DB, ROOT

KEY = ROOT / "data" / "push.pem"


class Device(BaseModel):
    endpoint: str = Field(max_length=2048, pattern=r"^https://[a-z0-9-]+\.push\.apple\.com/[a-zA-Z0-9_./~+=%-]+$")
    keys: dict[str, str]

    @field_validator("keys")
    @classmethod
    def check_keys(cls, values):
        for name, size in (("auth", 16), ("p256dh", 65)):
            value = values.get(name, "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,90}={0,2}", value):
                raise ValueError("Invalid subscription key")
            if len(base64.urlsafe_b64decode(value + "==")) != size:
                raise ValueError("Incorrect subscription key size")
        return {key: values[key] for key in ("auth", "p256dh")}


def public_key():
    if not KEY.exists():
        key = Vapid()
        key.generate_keys()
        key.save_key(str(KEY))
    key = Vapid.from_file(str(KEY))
    raw = key.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def deliver(device, period):
    # Never include the plan, routine, pantry or private hostname in the payload.
    signer = Vapid.from_file(str(KEY))
    # py-vapid's subject regex only accepts bare HTTPS hosts. Use the fixed
    # project contact URL including its path, never a client-provided subject.
    signer.conf = {"no-strict": True}
    return webpush(subscription_info=device.model_dump(), data=json.dumps({"period":period}),
                   vapid_private_key=signer, timeout=15, ttl=3600,
                   vapid_claims={"sub":"https://github.com/swooshie/iChef"})


def send_due(path, period, now):
    hour = {"morning":6, "evening":20}[period]
    if not hour <= now.hour < hour + 3:
        return
    stamp = f"{now.date()}-{period}"
    with kitchen.kitchen(path) as db:
        rows = db.execute("SELECT endpoint,body FROM push_devices WHERE last_sent != ?", (stamp,)).fetchall()
    failed = False
    for endpoint, body in rows:
        try:
            deliver(Device.model_validate_json(body), period)
        except WebPushException as exc:
            if exc.response is not None and exc.response.status_code in (404, 410):
                with kitchen.kitchen(path) as db:
                    db.execute("DELETE FROM push_devices WHERE endpoint=?", (endpoint,))
            else:
                failed = True
            continue
        with kitchen.kitchen(path) as db:
            db.execute("UPDATE push_devices SET last_sent=? WHERE endpoint=?", (stamp, endpoint))
    if failed:
        raise RuntimeError("Could not deliver a briefing notification")


if __name__ == "__main__":
    send_due(DB, sys.argv[1], datetime.now())
