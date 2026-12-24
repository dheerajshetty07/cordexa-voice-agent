"""
token_server.py — Cordexa Dental Token & Static File Server

Provides:
  - GET /          -> Serves frontend/index.html (and other static files)
  - GET /api/token -> Issues a LiveKit JWT with the agent dispatch embedded

Usage:
    python token_server.py
    # or via uv:
    py -m uv run token_server.py

The server runs on http://localhost:8080
"""

import json
import logging
import time
import os
import secrets
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from livekit.api import (
    AccessToken,
    VideoGrants,
    RoomConfiguration,
    RoomAgentDispatch,
)

# ─── Environment ──────────────────────────────────────────────────────────────
load_dotenv(Path(__file__).with_name(".env.local"))
FRONTEND_DIR = Path(__file__).parent / "frontend"

LIVEKIT_API_KEY    = os.getenv("LIVEKIT_API_KEY", "").strip()
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "").strip()
LIVEKIT_URL        = os.getenv("LIVEKIT_URL", "").strip()

ROOM_NAME  = "reception-room"
# Matches `agent.py dev`. Set AGENT_NAME=dental-receptionist to test this page
# against the deployed cloud worker instead.
DEFAULT_AGENT_NAME = "dental-receptionist-local"
AGENT_NAME = os.getenv("AGENT_NAME", "").strip() or DEFAULT_AGENT_NAME

# Local only by default, so others on the network cannot start calls on your keys.
HOST = os.getenv("HOST", "127.0.0.1").strip()

# ─── Guardrails (override via .env.local) ─────────────────────────────────────
ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()
]
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "30"))
TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", "600"))
ROOM_EMPTY_TIMEOUT_SECONDS = int(os.getenv("ROOM_EMPTY_TIMEOUT_SECONDS", "15"))

_rate_hits: dict[str, list[float]] = {}
_rate_lock = threading.Lock()


def is_rate_limited(ip: str, now: float | None = None) -> bool:
    """Sliding one-minute window per client IP."""
    now = time.time() if now is None else now
    with _rate_lock:
        recent = [t for t in _rate_hits.get(ip, []) if t > now - 60]
        if len(recent) >= RATE_LIMIT_PER_MINUTE:
            _rate_hits[ip] = recent
            return True
        recent.append(now)
        _rate_hits[ip] = recent
        return False


def is_origin_allowed(origin: str | None, host: str | None) -> bool:
    """No Origin header (same-origin fetch, curl) is fine; otherwise the origin
    must match this server or be in ALLOWED_ORIGINS."""
    if not origin:
        return True
    if urlparse(origin).netloc == (host or ""):
        return True
    return origin in ALLOWED_ORIGINS


# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
logger = logging.getLogger("token-server")


# ─── HTTP Handler ─────────────────────────────────────────────────────────────

class TokenHandler(BaseHTTPRequestHandler):
    # Silence the default per-request access log noise
    def log_message(self, fmt, *args):
        logger.debug(fmt % args)

    def _send(self, status: int, content_type: str, body: bytes, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: dict, status: int = 200, extra: dict | None = None):
        self._send(status, "application/json", json.dumps(data).encode("utf-8"), extra)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/token":
            self._handle_token(question_first=parsed.query == "start=question")
            return

        # ── Static files ──────────────────────────────────────────────────────
        root = FRONTEND_DIR
        rel  = parsed.path.lstrip("/") or "index.html"
        target = (root / rel).resolve()

        # Basic path traversal guard
        if not target.is_relative_to(root.resolve()):
            self.send_error(403, "Forbidden")
            return

        if target.is_file():
            ctype = {
                ".html": "text/html; charset=utf-8",
                ".css":  "text/css",
                ".js":   "application/javascript",
                ".ico":  "image/x-icon",
                ".png":  "image/png",
            }.get(target.suffix, "application/octet-stream")
            self._send(200, ctype, target.read_bytes())
        else:
            self.send_error(404, "Not Found")

    def _handle_token(self, question_first: bool = False):
        if not is_origin_allowed(self.headers.get("Origin"), self.headers.get("Host")):
            self._json({"error": "Origin not allowed"}, 403)
            return

        if is_rate_limited(self.client_address[0]):
            self._json(
                {"error": "Too many requests. Please wait a minute."}, 429, {"Retry-After": "60"}
            )
            return

        if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET or not LIVEKIT_URL:
            logger.error("LiveKit credentials missing from .env.local")
            self._json({"error": "LiveKit keys are missing. Check .env.local."}, 500)
            return

        suffix = secrets.token_hex(4)
        identity = f"patient-{suffix}"

        try:
            # Unique room per call: callers never share a room or hear stale agents.
            room_name = f"{ROOM_NAME}-{suffix}"

            # Build JWT. The agent dispatch is embedded in the token, so LiveKit
            # sends Maya the instant the caller joins (no extra API call, and
            # no duplicate dispatches).
            token = (
                AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
                .with_identity(identity)
                .with_name("Caller")
                .with_ttl(timedelta(seconds=TOKEN_TTL_SECONDS))
                .with_grants(
                    VideoGrants(
                        room_join=True,
                        room=room_name,
                        room_create=True,   # lets first joiner create the room
                        can_publish=True,
                        can_subscribe=True,
                    )
                )
                .with_room_config(
                    RoomConfiguration(
                        empty_timeout=ROOM_EMPTY_TIMEOUT_SECONDS,
                        max_participants=3,  # caller + Maya (+1 spare)
                        agents=[RoomAgentDispatch(agent_name=AGENT_NAME)],
                    )
                )
            )
            if question_first:  # Maya answers instead of greeting first
                token = token.with_attributes({"call.question_first": "true"})
            jwt = token.to_jwt()
            logger.info(f"Token issued for identity: {identity} (room {room_name})")

            self._json({"token": jwt, "url": LIVEKIT_URL, "room": room_name})

        except Exception:
            logger.exception("Failed to generate token")
            self._json({"error": "Failed to create token"}, 500)


# ─── Server bootstrap ─────────────────────────────────────────────────────────

def create_server(port: int = 8080) -> ThreadingHTTPServer:
    # Threaded: browsers open spare connections, and one idle connection would
    # otherwise block every other request.
    return ThreadingHTTPServer((HOST, port), TokenHandler)


def run(port: int = 8080) -> None:
    httpd = create_server(port)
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
