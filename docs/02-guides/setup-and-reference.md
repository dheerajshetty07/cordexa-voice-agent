# Cordexa Dental AI Voice Receptionist

> **Docs moved (2026-12-18):** all project docs now live in docs/. See [docs/README.md](../README.md) for the index. File names changed: README.md is now setup-and-reference.md, HANDOFF.md is now handoff-log.md, PROJECT_HANDBOOK.md is now project-handbook.md.


A local demo of a browser-based, voice-first AI receptionist for a dental clinic — built with **LiveKit Agents v1.5.1**, **Google Gemini 3.1 Flash Live Preview** (native audio), and a single-file Python backend.

> **Demo only** — no real clinic, no real database, no Twilio, no phone calls.

------------------------------------------------------------------------

## Latest Progress

### 2026-03-28 17:07:10 -04:00

-   Pushed the current working build to GitHub at commit `2b2760b10d8d198e9915c3381f03643f52cbd0ff`.
-   Redeployed the LiveKit Cloud worker successfully. Current running version: `v20260328210208`.
-   Re-verified the production path end to end: `https://cordexa-voice-agent.vercel.app/` loads, the public `/api/token` endpoint returns `200`, and the token response still points to `wss://cordexa-z8sn480x.livekit.cloud`.
-   Deployment issue encountered: after adding the Vercel root `package.json`, the LiveKit CLI auto-detected the repo as a Node agent and refused to deploy the Python worker.
-   Safe workaround used: deployed from a temporary Python-only workspace containing the worker files, then removed that temporary folder after the deployment succeeded.

### 2026-03-28 16:21:47 -04:00

-   Declared the current public + local setup as the known-good recovery baseline for this project.
-   Baseline Git commit: `dfa84f342d30c74aad6595ca9ffd2a40b92cbd84`
-   Public demo URL: `https://cordexa-voice-agent.vercel.app/`
-   LiveKit Cloud agent:
    -   agent ID: `CA_8F37HRZjfrdP`
    -   version: `v20260328192506`
    -   region: `us-east`
    -   status at baseline capture: `Running`
-   This is the version future work should compare against if a prompt, UI, deployment, or tool-flow change causes regressions.

### 2026-03-28 15:59:24 -04:00

-   The public demo is now live successfully on Vercel at `https://cordexa-voice-agent.vercel.app/`.
-   The voice worker is deployed successfully on LiveKit Cloud and is running in `us-east`.
-   End-to-end public verification passed: the Vercel site loads, the production `/api/token` endpoint returns `200`, and the browser can request a valid LiveKit token for the deployed worker flow.
-   The local demo path remains intact, so future changes can still be tested through `token_server.py` and `agent.py dev`.
-   Added a separate non-technical overview document for dental clinic stakeholders.

### 2026-03-28 15:36:36 -04:00

-   Added a Vercel-safe public demo path without disturbing the local Python demo flow.
-   The new serverless token endpoint lives at `api/token.mjs` and was smoke-tested successfully against the current LiveKit project.
-   The browser UI still works locally through `token_server.py`, so local iteration and testing remain intact.
-   LiveKit Cloud agent hosting is now live; the remaining public-demo step is Vercel project setup plus environment variables.

### 2026-03-28 14:37:40 -04:00

-   Updated the UI accent color to a lighter pastel blue for the logo tile, `AI Voice Receptionist` heading, and idle `Call Maya` button.
-   Maya's active voice is now `Sulafat`, which is warmer and more natural than the earlier baseline.
-   Added GitHub safety guardrails: a new `.gitignore`, a checked-in `.env.example`, and a sanitized `.env.txt` reference file.
-   Completed a release-readiness audit for GitHub and future Vercel deployment without changing the current app architecture.

### 2026-03-28 14:08:30 -04:00

-   Fixed the blocking Maya join issue. The previous "Connected -- waiting for Maya..." hang came from a worker crash in `agent.py`, not from the frontend.
-   The worker now uses the compatible `Agent` + `AgentSession` + `google.realtime.RealtimeModel` path for the installed LiveKit stack.
-   The demo was re-tested successfully end-to-end: token generation, agent dispatch, room join, audio subscription, and appointment booking all worked.
-   Maya now runs on `gemini-3.1-flash-live-preview`.
-   Maya's initial Gemini 3.1 voice baseline was `Vindemiatrix`, chosen as a gentler receptionist option than `Puck`.
-   No demo behavior changes are pending in this pass; the next pass is voice polish only.

### Voice Refinement Candidates

Google's Gemini docs say Live native-audio models can use the same prebuilt voice set as Gemini TTS. The current live choice is `Sulafat`. These are the strongest receptionist-friendly options to keep testing:

| Voice | Official descriptor | Why it is worth testing |
|----|----|----|
| `Sulafat` | Warm | Current live voice. Stronger warmth and a more human welcome than the earlier baseline. |
| `Vindemiatrix` | Gentle | Calm and polished; still the safest fallback if `Sulafat` feels too expressive. |
| `Achird` | Friendly | Good if Maya should feel slightly friendlier without sounding cartoonish. |
| `Achernar` | Soft | Useful if we want a softer, more delicate tone than the current baseline. |
| `Despina` | Smooth | Good premium front-desk option with controlled, polished delivery. |
| `Algieba` | Smooth | Another polished option that may sound a bit more natural depending on phrasing. |
| `Aoede` | Breezy | Could sound airy and natural, though it may lean a little casual. |
| `Gacrux` | Mature | Worth testing if we want Maya to sound more seasoned and grounded. |

------------------------------------------------------------------------

## What Was Built

### Overview

A user opens a browser, clicks **Call Maya**, and speaks naturally. The AI receptionist "Maya" responds in real-time voice using Google's Gemini Live model. Maya can:

1.  **Greet the caller** warmly and introduce herself
2.  **Answer dental FAQs** (hours, services offered)
3.  **Collect patient details** — name and preferred appointment time
4.  **Book an appointment** via a tool call that writes to `appointments.json`
5.  **Confirm** the booking verbally

------------------------------------------------------------------------

## Architecture

``` mermaid
flowchart TD
    User[Patient / Caller]
    Browser[Browser UI<br/>frontend/index.html]
    TokenLocal[token_server.py<br/>local token + static server]
    TokenVercel[Vercel /api/token<br/>api/token.mjs]
    LiveKit[LiveKit Cloud Room<br/>wss://cordexa-z8sn480x.livekit.cloud]
    Agent[Python Voice Worker<br/>agent.py]
    Gemini[Google Gemini Live<br/>gemini-3.1-flash-live-preview]
    Storage[(appointments.json<br/>demo booking storage)]

    User -->|speaks + listens| Browser
    Browser -->|local dev token request| TokenLocal
    Browser -->|production token request| TokenVercel
    TokenLocal -->|JWT + agent dispatch| LiveKit
    TokenVercel -->|JWT + agent dispatch| LiveKit
    Browser -->|WebRTC audio via LiveKit SDK| LiveKit
    LiveKit -->|audio tracks + room events| Agent
    Agent <--> |native audio + reasoning| Gemini
    Agent -->|mock bookings| Storage
```

```         
Browser (HTML/JS)
    │  WebSocket (LiveKit Client SDK)
    ▼
LiveKit Cloud (wss://your-project.livekit.cloud)
    │  Audio tracks
    ▼
Python Agent (agent.py)  ◄──► Google Gemini Realtime API
    │
    └── writes appointments.json

token_server.py  ◄── GET /api/token ── Browser
    │
    └── issues LiveKit JWT + dispatches agent
    └── serves frontend/ static files on :8080
```

### Components

| File | Purpose |
|----|----|
| `agent.py` | LiveKit Agent worker — runs Maya, handles audio + tools |
| `token_server.py` | HTTP server: serves the demo UI, generates JWT tokens, dispatches agent |
| `frontend/index.html` | Browser UI — connects to LiveKit room, shows visualizer & transcript |
| `frontend/style.css` | Dark-mode CSS for the demo UI |
| `appointments.json` | Auto-created — stores booked appointments (in-memory equivalent) |
| `.env.local` | API keys (not committed to git) |
| `.env.example` | Safe template for local environment variables |
| `pyproject.toml` | Python dependencies managed by `uv` |

------------------------------------------------------------------------

## Tech Stack

| Layer | Technology |
|----|----|
| Agent framework | `livekit-agents >= 1.5.1` |
| LLM / Voice | Google Gemini 3.1 Flash Live Preview (native audio) via `livekit-plugins-google` |
| Voice transport | LiveKit Cloud |
| Token server | Python `http.server` stdlib (no FastAPI needed) |
| Frontend | Vanilla HTML + CSS + JS + LiveKit Client SDK (CDN) |
| Env management | `python-dotenv`, `uv` |

------------------------------------------------------------------------

## Key Design Decisions

### `Agent` + `AgentSession` Pattern (v1.5.1)

LiveKit Agents v1.5.1 uses a clean composition model:

``` python
class DentalReceptionist(Agent):
    def __init__(self):
        super().__init__(
            instructions=INSTRUCTIONS,
            llm=google.realtime.RealtimeModel(...),  # native audio model
        )

    @llm.function_tool
    async def book_appointment(self, patient_name: str, date: str, time: str) -> str:
        ...

session = AgentSession()
await session.start(agent=DentalReceptionist(), room=ctx.room)
```

> **Gotcha:** `MultimodalAgent` does **not** exist as a separate importable class in v1.5.1. The `Agent` base class IS the multimodal agent — you pass a `RealtimeModel` as the `llm=` parameter.

### `@llm.function_tool` Decorator

Tool registration uses `@llm.function_tool` (NOT `@llm.ai_callable` which doesn't exist in v1.5.1):

``` python
class DentalReceptionist(Agent):
    @llm.function_tool(description="Book a dental appointment")
    async def book_appointment(self, patient_name: str, date: str, time: str) -> str:
        ...
```

Define the tools directly on the agent class and LiveKit will register them automatically.

### Token Server Threading Fix

The token server uses Python's stdlib `HTTPServer` (synchronous). Agent dispatch requires `asyncio`, creating a conflict. The fix: run `asyncio.run()` in a **dedicated background thread** so each token request gets its own isolated event loop:

``` python
t = threading.Thread(target=dispatch_agent_sync, args=(ROOM_NAME,), daemon=True)
t.start()
```

------------------------------------------------------------------------

## Bugs Fixed (vs. Previous Version)

| Bug | Root Cause | Fix |
|----|----|----|
| `ImportError: cannot import name 'MultimodalAgent'` | Class doesn't exist at that import path in v1.5.1 | Use `Agent` from `livekit.agents` instead |
| `AttributeError: llm has no attribute 'ai_callable'` | Decorator was renamed | Use `@llm.function_tool` |
| Agent session not starting | Wrong API: `agent.start(room, participant)` | Use `AgentSession().start(agent=..., room=...)` |
| `agent.say()` not working | Method lives on session, not agent | Use `self.session.say()` in `on_enter()` |
| `asyncio.run()` conflict in HTTP handler | Sync handler can't call `asyncio.run()` if loop already exists | Dispatch in a background `threading.Thread` |

------------------------------------------------------------------------

## Prerequisites

-   Python 3.10–3.12
-   [`uv`](https://github.com/astral-sh/uv) (`pip install uv`)
-   A [LiveKit Cloud](https://cloud.livekit.io) account (free tier works)
-   A [Google AI Studio](https://aistudio.google.com) API key with Gemini access

------------------------------------------------------------------------

## Release Readiness Audit

### Current Status

| Area | Status | Notes |
|----|----|----|
| Local demo runtime | Pass | The current local demo path is working: frontend loads, `/api/token` issues tokens, and the LiveKit worker can join and speak. |
| GitHub push safety | Pass with guardrails | Safe to push after keeping `.env.local` private and using the new `.gitignore`. `.env.txt` has been sanitized and `.env.example` is the only env template that should be committed. |
| Public demo deployment | Pass | The split deployment is now live: Vercel serves the frontend and `/api/token`, while LiveKit Cloud hosts the voice worker. |

### Known-Good Recovery Baseline

Use this section as the fallback reference if future changes break the demo.

-   **Baseline Git commit**: `2b2760b10d8d198e9915c3381f03643f52cbd0ff`
-   **Public URL**: `https://cordexa-voice-agent.vercel.app/`
-   **Vercel project name**: `cordexa-voice-agent`
-   **Vercel production deployment status**: `READY`
-   **LiveKit Cloud agent ID**: `CA_8F37HRZjfrdP`
-   **LiveKit Cloud version**: `v20260328210208`
-   **LiveKit Cloud region**: `us-east`
-   **LiveKit Cloud status at capture**: `Running`
-   **Current live model**: `gemini-3.1-flash-live-preview`
-   **Current live voice**: `Sulafat`

What was verified in this baseline:

-   the local demo loads at `http://localhost:8080`
-   the local `/api/token` endpoint returns a valid token
-   the public site loads at `https://cordexa-voice-agent.vercel.app/`
-   the public `/api/token` endpoint returns `200` with a valid token
-   the LiveKit Cloud worker is deployed and running

How to think about future changes from this baseline:

-   **UI-only or Vercel token changes**: compare against the public Vercel deployment and redeploy Vercel if needed
-   **Prompt, tool, or voice changes in `agent.py`**: compare against the LiveKit Cloud worker state and redeploy LiveKit Cloud if needed
-   **Local debugging**: the original local `token_server.py` + `agent.py dev` loop remains the safest sandbox for testing before touching the public demo

### Deployment Shape

-   The original single-process local setup was **not** a direct Vercel target because Vercel does not host long-running worker processes like `agent.py dev`.
-   The working public setup is now a **split deployment**:
    -   **Vercel** hosts the browser UI and the serverless `/api/token` endpoint
    -   **LiveKit Cloud** hosts the always-on voice worker
-   This keeps the public demo interactive without breaking the local development loop.
-   `appointments.json` is still local-file demo storage, so it should be treated as temporary demo-only state rather than durable production storage.

### GitHub Safety Notes

-   Keep `.env.local` local only. Do not commit real API keys.
-   Rotate any credentials that were ever stored in a shareable scratch file before publishing the repo.
-   Do not commit log files, local virtual environments, or runtime data files such as `appointments.json`.
-   The new `.gitignore` covers the main local-only artifacts for this project.

### Vercel Public Demo Path

The repo now supports two serving modes:

-   **Local development**: `token_server.py` serves `frontend/` and issues `/api/token` locally on `http://localhost:8080`
-   **Vercel public demo**: `api/token.mjs` handles `/api/token` as a Vercel Function, while `vercel.json` rewrites `/` and `/style.css` to the static files in `frontend/`

Required Vercel environment variables:

-   `LIVEKIT_URL`
-   `LIVEKIT_API_KEY`
-   `LIVEKIT_API_SECRET`

Because the voice worker now runs on LiveKit Cloud, the Vercel frontend/token deployment does **not** need `GOOGLE_API_KEY`.

### Successful Deployment Notes

How the current public deployment was completed:

-   **LiveKit Cloud**
    -   Added the LiveKit project to the CLI using the existing project URL, API key, and API secret
    -   Ran `lk agent create . --secrets-file .env.local --ignore-empty-secrets --silent --yes --region us-east`
    -   LiveKit generated `livekit.toml`, `Dockerfile`, and `.dockerignore`
    -   The agent worker is running in `us-east`
-   **Vercel**
    -   Imported the GitHub repository
    -   Added `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` as environment variables
    -   Used `vercel.json` rewrites plus `api/token.mjs` for the public demo route
    -   Verified the deployed site at `https://cordexa-voice-agent.vercel.app/`
-   **LiveKit deploy caveat**
    -   After adding the root `package.json` for Vercel, the LiveKit CLI tried to auto-detect this repo as a Node agent
    -   The safe workaround was to deploy from a temporary Python-only workspace containing `agent.py`, `clinic_data.py`, `pyproject.toml`, `uv.lock`, `Dockerfile`, `.dockerignore`, and `livekit.toml`
    -   The temporary deploy workspace was deleted immediately after the deploy succeeded, and the repo itself was not restructured

------------------------------------------------------------------------

## Setup

### 1. Clone & install dependencies

``` bash
cd cordexa-voice-agent
py -m uv sync
```

### 2. Configure environment

Create `.env.local` (already exists in this repo):

``` env
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_api_key
LIVEKIT_API_SECRET=your_api_secret
GOOGLE_API_KEY=your_google_api_key
```

### 3. Run (two terminals)

**Terminal 1 — Token Server & Frontend:**

``` bash
py -m uv run token_server.py
```

**Terminal 2 — Agent Worker:**

``` bash
py -m uv run agent.py dev
```

### 4. Open the demo

Navigate to [**http://localhost:8080**](http://localhost:8080){.uri}, click **Call Maya**, and speak to Maya.

------------------------------------------------------------------------

## Quick Local Run Commands

If you just want to run the demo locally from the project root, these are the exact commands to use.

### First time setup

``` powershell
cd d:\cordexa-voice-agent
py -m uv sync
```

### Start the local frontend + token server

Open a PowerShell window and run:

``` powershell
cd d:\cordexa-voice-agent
py -m uv run token_server.py
```

### Start the local Maya worker

Open a second PowerShell window and run:

``` powershell
cd d:\cordexa-voice-agent
py -m uv run agent.py dev
```

### Open the local demo

Open this URL in your browser:

``` text
http://localhost:8080
```

### Test a different voice locally

If you want to test a different voice without changing the public deployment:

1.  Change `VOICE_NAME` in `agent.py`
2.  Save the file
3.  Restart the local worker command:

``` powershell
cd d:\cordexa-voice-agent
py -m uv run agent.py dev
```

This only affects the local test flow until the worker is redeployed to LiveKit Cloud.

------------------------------------------------------------------------

## How the Call Flow Works

```         
1. Browser clicks "Call Maya"
2. Browser fetches GET /api/token
3. token_server.py:
   a. Issues a signed LiveKit JWT for identity "patient-xxxxxx"
   b. Fires dispatch_agent_sync() in a background thread
      → calls LiveKit API: AgentDispatchService.create_dispatch()
4. Browser connects to LiveKit room using the JWT
5. LiveKit routes the dispatch to the agent.py worker
6. agent.py:
   a. ctx.connect() — joins the room
   b. wait_for_participant() — waits for the browser user
   c. Creates DentalReceptionist + AgentSession
   d. session.start() — begins the Gemini Realtime session
   e. on_enter() fires → Maya greets the caller
7. Audio streams bidirectionally via LiveKit WebRTC
8. If Maya calls book_appointment():
   a. `DentalReceptionist.book_appointment()` runs
   b. Appointment saved to appointments.json
   c. Returns confirmation string → Maya speaks it aloud
```

------------------------------------------------------------------------

## File: `appointments.json`

Auto-created on first booking. Example content:

``` json
[
  {
    "name": "John Smith",
    "time": "Tuesday at 2 PM"
  }
]
```

------------------------------------------------------------------------

## Extending the Demo

| Goal | Where to change |
|----|----|
| Change Maya's personality | `INSTRUCTIONS` string in `agent.py` |
| Change voice | `VOICE_NAME` in `agent.py` — current live voice is `Sulafat` |
| Add more tools | Add methods directly to `DentalReceptionist` with `@llm.function_tool` |
| Use a real database | Replace `appointments.json` logic in `book_appointment()` |
| Add n8n webhook on booking | POST to `N8N_WEBHOOK_URL` env var inside `book_appointment()` |
| Send to production | Add auth, rate limiting, HTTPS to `token_server.py` |

------------------------------------------------------------------------

## Troubleshooting

| Symptom | Likely Cause | Solution |
|----|----|----|
| `401 Unauthorized` from LiveKit | JWT missing `room_create=True` | Already fixed — token_server grants `room_create` |
| Agent doesn't join after clicking Call Maya | Agent worker not running | Run `py -m uv run agent.py dev` in a separate terminal |
| `ImportError` on agent startup | Wrong livekit-agents version | Run `py -m uv sync` to reinstall |
| No audio from Maya | Gemini API key invalid or quota exceeded | Check `GOOGLE_API_KEY` in `.env.local` |
| `GOOGLE_API_KEY` not picked up | Agent uses env var directly | The `google.realtime.RealtimeModel` reads `GOOGLE_API_KEY` automatically |

------------------------------------------------------------------------

## Edge Case Testing Checklist

Use this checklist before pushing or demoing:

| Scenario | Expected behavior | Current status |
|----|----|----|
| Missing `.env.local` values | `/api/token` should return a clear 500 misconfiguration error instead of silently failing | Covered |
| Agent worker not running | Frontend connects to LiveKit but Maya never joins; operator should see the worker-side issue in logs | Covered operationally, but still a manual dependency |
| Browser microphone permission denied | Caller cannot publish audio; browser should surface the permission block | Depends on browser permissions |
| Invalid or exhausted Google API key | Maya should fail to speak; check worker logs for model/auth errors | Covered operationally via logs |
| Invalid LiveKit credentials | `/api/token` or agent dispatch fails fast with a server-side error | Covered |
| Duplicate bookings | Maya refuses a time within an hour of another booking and offers free ones | Covered per worker (storage is a local file) |
| Corrupted `appointments.json` | Loader falls back to an empty list rather than crashing startup | Covered |
| Network drop during call | LiveKit disconnect handler should reset the button state and status text | Covered |
| Repeated connect/disconnect clicks | UI should return to a stable `Call Maya` state after disconnect | Covered in local demo flow |

------------------------------------------------------------------------

## Error Handling Measures

Current safeguards already in the code:

-   `token_server.py` validates that required LiveKit env vars exist before issuing tokens.
-   Agent dispatch failures are logged as warnings so the token request itself does not crash the frontend.
-   `agent.py` handles missing or malformed `appointments.json` by falling back to an empty list.
-   Frontend connection failures update the status text instead of leaving the UI in a silent failure state.
-   Frontend disconnect handling removes stale audio elements and restores the idle button state.

Known gaps to keep in mind:

-   There is no retry/backoff logic yet for dispatch or realtime model startup.
-   There is no user-facing toast or inline error panel for mic-denied, quota, or worker-offline failures.
-   `appointments.json` writes are single-file demo writes, not concurrent or durable production storage.
-   There is no automated CI test suite yet; current verification is mostly smoke-testing and manual browser validation.

------------------------------------------------------------------------

*Built with LiveKit Agents v1.5.1 · Google Gemini 3.1 Flash Live Preview · March 2026*
