# Deployment and Guardrails

## Two deploy targets
| Part | Host | What deploys | How |
|---|---|---|---|
| Website + token API | Vercel | `frontend/`, `api/token.mjs`, `lib/` | Push to GitHub (auto-deploy) |
| Maya (voice worker) | LiveKit Cloud (`us-east`) | `agent.py`, `Dockerfile`, `pyproject.toml`, `uv.lock` | LiveKit CLI deploy (see note) |

**Worker deploy note:** because of the root `package.json`, the LiveKit CLI may detect a Node project. Workaround
from the [handoff log](../03-operations/handoff-log.md): deploy from a temporary folder containing only the Python
worker files. With the Dockerfile fixed to Python 3.12 in Phase 2, try a normal deploy first.

## Settings (all optional, safe defaults)
| Variable | Default | Where to set | Purpose |
|---|---|---|---|
| `MAX_CALL_SECONDS` | 600 | worker (LiveKit secrets / `.env.local`) | Hard cap on call length |
| `MODEL_NAME` | `gemini-3.1-flash-live-preview` | worker | Gemini Live model |
| `FALLBACK_MODEL` | empty | worker | Model to retry with if the primary fails |
| `ALLOWED_ORIGINS` | empty (same-origin only) | Vercel / `.env.local` | Extra sites allowed to call `/api/token` |
| `RATE_LIMIT_PER_MINUTE` | 10 Vercel, 30 local | Vercel / `.env.local` | Token requests per IP per minute |
| `TOKEN_TTL_SECONDS` | 600 | Vercel / `.env.local` | How long a token stays valid |
| `ROOM_EMPTY_TIMEOUT_SECONDS` | 15 | Vercel / `.env.local` | Close empty rooms quickly |

Required secrets (never commit): `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `GOOGLE_API_KEY`.

## Guardrails in place
- Unique room per call, token-embedded agent dispatch, 10-minute token and call caps.
- Per-IP rate limit and CORS lock-down on the token endpoint.
- Transcript and booking text rendered as plain text (no HTML injection).

## Remaining risks and next hardening steps
1. The Vercel limiter is per instance. For a hard cap, add Vercel Firewall rate-limit rules or Vercel KV / Upstash Redis.
2. No login: anyone with the URL can talk to Maya. For a public launch, add a simple access code or bot check (Cloudflare Turnstile).
3. Set a **spending limit** in Google AI Studio / Cloud billing and a usage alert in LiveKit Cloud. These are your real cost backstop.
4. `appointments.json` is demo storage and disappears on cloud restarts (see the CRM ideas doc).

## Running the tests
```powershell
npm test                                                    # token endpoint (Node)
.venv\Scripts\python.exe -m unittest discover -s tests -v   # token server + booking tool (Python)
```
