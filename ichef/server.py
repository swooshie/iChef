"""One model process with separate loopback listeners for Windows and Tailscale Serve."""
import json
import socket
from contextlib import ExitStack

import uvicorn
from starlette.responses import PlainTextResponse, RedirectResponse

from ichef.app import app
from ichef.paths import ROOT

LOCAL, MOBILE = 8015, 8016
ACCESS = ROOT / "data" / "tailscale.json"


def authorized(headers):
    try:
        config = json.loads(ACCESS.read_text(encoding="utf-8-sig"))
        login = headers.get("tailscale-user-login")
        return bool(login and login == config["login"]
                    and headers.get("origin", "https://" + config["host"]) == "https://" + config["host"])
    except (OSError, ValueError, TypeError, KeyError):
        return False


async def kitchen(scope, receive, send):
    if scope["type"] == "lifespan" or scope["server"][1] == LOCAL:
        return await app(scope, receive, send)
    if scope["type"] != "http":
        return await send({"type": "websocket.close"})
    from starlette.datastructures import Headers
    path = scope["path"]
    if not authorized(Headers(scope=scope)):
        response = PlainTextResponse("Private kitchen", status_code=403)
    elif path == "/":
        response = RedirectResponse("/voice/")
    elif path in ("/chat", "/kitchen", "/briefings", "/push/key", "/push/device") or path.startswith("/voice/"):
        return await app(scope, receive, send)
    else:
        response = PlainTextResponse("Not available on mobile", status_code=404)
    await response(scope, receive, send)


def main():
    with ExitStack() as stack:
        listeners = []
        for port in (LOCAL, MOBILE):
            listener = stack.enter_context(socket.socket())
            listener.bind(("127.0.0.1", port))
            listeners.append(listener)
        config = uvicorn.Config(kitchen, proxy_headers=False, log_config=None, access_log=False)
        uvicorn.Server(config).run(sockets=listeners)


if __name__ == "__main__":
    main()
