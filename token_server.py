"""
token_server.py — Cordexa Dental Token & Static File Server

Provides:
  - GET /          -> Serves frontend/index.html (and other static files)
  - GET /api/token -> Issues a LiveKit JWT and dispatches the agent to the room

Usage:
    python token_server.py
    # or via uv:
    py -m uv run token_server.py

The server runs on http://localhost:8080
"""

import json
import logging
import os
import random
import string
import threading
import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from livekit.api import AccessToken, VideoGrants, LiveKitAPI, CreateAgentDispatchRequest

# ─── Environment ──────────────────────────────────────────────────────────────
load_dotenv(".env.local")

LIVEKIT_API_KEY    = os.getenv("LIVEKIT_API_KEY", "").strip()
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "").strip()
LIVEKIT_URL        = os.getenv("LIVEKIT_URL", "").strip()

ROOM_NAME  = "reception-room"
AGENT_NAME = "dental-receptionist"

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
logger = logging.getLogger("token-server")


# ─── Agent dispatcher (runs in its own event loop on a background thread) ─────

def dispatch_agent_sync(room_name: str) -> None:
    """
    Dispatches the dental-receptionist worker to the given room.
    Runs in a dedicated thread so it doesn't block the HTTP handler
    and doesn't conflict with any existing event loop.
    """
    async def _dispatch():
        try:
            async with LiveKitAPI(
                url=LIVEKIT_URL,
                api_key=LIVEKIT_API_KEY,
                api_secret=LIVEKIT_API_SECRET,
            ) as lkapi:
                logger.info(f"Dispatching agent '{AGENT_NAME}' → room '{room_name}'")
                await lkapi.agent_dispatch.create_dispatch(
                    CreateAgentDispatchRequest(
                        room=room_name,
                        agent_name=AGENT_NAME,
                    )
                )
                logger.info("Agent dispatch successful")
        except Exception as exc:
            # Non-fatal: in dev mode with auto-dispatch configured the agent
            # may already be handling the room. Log the warning and continue.
            logger.warning(f"Explicit dispatch skipped/failed: {exc}")

    asyncio.run(_dispatch())


# ─── HTTP Handler ─────────────────────────────────────────────────────────────

class TokenHandler(BaseHTTPRequestHandler):
    # Silence the default per-request access log noise
    def log_message(self, fmt, *args):
        logger.debug(fmt % args)

    def _ok(self, content_type: str = "text/html"):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

    def _json(self, data: dict):
        body = json.dumps(data).encode("utf-8")
        self._ok("application/json")
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/token":
            self._handle_token()
            return

        # ── Static files ──────────────────────────────────────────────────────
        root = Path(__file__).parent / "frontend"
        rel  = parsed.path.lstrip("/") or "index.html"
        target = (root / rel).resolve()

        # Basic path traversal guard
        if not str(target).startswith(str(root.resolve())):
            self.send_error(403, "Forbidden")
            return

        if target.is_file():
            ctype = {
                ".html": "text/html",
                ".css":  "text/css",
                ".js":   "application/javascript",
                ".ico":  "image/x-icon",
                ".png":  "image/png",
            }.get(target.suffix, "application/octet-stream")
            self._ok(ctype)
            self.wfile.write(target.read_bytes())
        else:
            self.send_error(404, "Not Found")

    def _handle_token(self):
        if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET or not LIVEKIT_URL:
            logger.error("LiveKit credentials missing from .env.local")
            self.send_error(500, "Server misconfiguration — check .env.local")
            return

        identity = "patient-" + "".join(
            random.choices(string.ascii_lowercase + string.digits, k=6)
        )

        try:
            # Build JWT
            token = (
                AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
                .with_identity(identity)
                .with_name("Caller")
                .with_grants(
                    VideoGrants(
                        room_join=True,
                        room=ROOM_NAME,
                        room_create=True,   # lets first joiner create the room
                        can_publish=True,
                        can_subscribe=True,
                    )
                )
            )
            jwt = token.to_jwt()
            logger.info(f"Token issued for identity: {identity}")

            # Dispatch the agent in a background thread (non-blocking)
            t = threading.Thread(
                target=dispatch_agent_sync,
                args=(ROOM_NAME,),
                daemon=True,
            )
            t.start()

            self._json({"token": jwt, "url": LIVEKIT_URL, "room": ROOM_NAME})

        except Exception as exc:
            logger.exception("Failed to generate token")
            self.send_error(500, str(exc))


# ─── Server bootstrap ─────────────────────────────────────────────────────────

def run(port: int = 8080) -> None:
    addr = ("", port)   # "" = 0.0.0.0 so it's reachable over LAN too
    httpd = HTTPServer(addr, TokenHandler)
    logger.info(f"Token Server → http://localhost:{port}")
    logger.info(f"  LiveKit URL : {LIVEKIT_URL}")
    logger.info(f"  Room        : {ROOM_NAME}")
    logger.info(f"  Agent       : {AGENT_NAME}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down…")
        httpd.server_close()


if __name__ == "__main__":
    run()
