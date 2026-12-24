# Maya: Real-Time Conversational Voice Agent

A browser-based AI voice agent you can simply talk to: no typing, no forms, no hold music. Maya listens, understands, and answers out loud in real time, and she can take real actions mid-conversation, such as booking an appointment, through LLM tool calling.

Built with **LiveKit Agents v1.5.1**, **Google Gemini 3.1 Flash Live Preview** (native audio), and a production-style split deployment on **Vercel** and **LiveKit Cloud**.

**Live demo:** [cordexa-voice-agent.vercel.app](https://cordexa-voice-agent.vercel.app/) (allow microphone access, click **Call Maya**, and speak)

> **Demonstration project.** Maya is showcased as a dental clinic front-desk receptionist, using fictional clinic details and simple demo storage. It is a working prototype of the conversation experience, not a full scheduling platform: there is no real clinic, production database, or telephony behind it.

---

## At a Glance

| What the user experiences | What is happening under the hood |
|---|---|
| Opens a webpage, clicks one button, and starts talking | The browser requests a short-lived signed token from a serverless endpoint and joins its own private real-time LiveKit (WebRTC) room |
| Maya replies immediately in a natural, warm voice | A native-audio realtime model (Gemini Live) handles speech understanding and voice output directly, instead of chaining separate speech-to-text and text-to-speech services |
| Maya answers clinic questions and stays in character | A persona prompt defines tone, scope, and booking flow; the voice was iterated from an early baseline to the current `Sulafat`, with a shortlist of candidates documented below |
| Maya books the appointment and confirms it out loud | The model calls a typed Python tool (`@llm.function_tool`) that saves the booking and returns a result Maya speaks back; the page also shows a live transcript and an "Appointment Booked" card |
| It works from a shared link, and can still be tested locally | Split deployment: Vercel hosts the UI and token function, LiveKit Cloud runs the always-on agent worker, and a local dev loop remains for safe iteration |

**Skills demonstrated:** real-time voice AI · LLM tool calling · prompt and persona design · WebRTC session architecture · serverless and cloud-worker deployment · secrets and environment hygiene · rate limiting and cost guardrails · error handling and operational documentation

---

## Voice Refinement Candidates

Google's Gemini docs say Live native-audio models can use the same prebuilt voice set as Gemini TTS. The current live choice is `Sulafat`. These are the strongest receptionist-friendly options to keep testing:

| Voice | Official descriptor | Why it is worth testing |
|---|---|---|
| `Sulafat` | Warm | Current live voice. Stronger warmth and a more human welcome than the earlier baseline. |
| `Vindemiatrix` | Gentle | Calm and polished; still the safest fallback if `Sulafat` feels too expressive. |
| `Achird` | Friendly | Good if Maya should feel slightly friendlier without sounding cartoonish. |
| `Achernar` | Soft | Useful if we want a softer, more delicate tone than the current baseline. |
| `Despina` | Smooth | Good premium front-desk option with controlled, polished delivery. |
| `Algieba` | Smooth | Another polished option that may sound a bit more natural depending on phrasing. |
| `Aoede` | Breezy | Could sound airy and natural, though it may lean a little casual. |
| `Gacrux` | Mature | Worth testing if we want Maya to sound more seasoned and grounded. |

---

## What Was Built

### Overview

A user opens a browser, clicks **Call Maya**, and speaks naturally. The AI receptionist "Maya" responds in real-time voice using Google's Gemini Live model. Maya can:

1. **Greet the caller** warmly and introduce herself
2. **Answer dental FAQs** (hours, services offered)
3. **Collect patient details** — name and preferred appointment time
4. **Book an appointment** via a tool call that writes to `appointments.json`
5. **Confirm** the booking verbally, while the page shows a live transcript and an "Appointment Booked" card

---

## Architecture

```mermaid
flowchart TD
    subgraph Client["User's browser"]
        B["Web UI<br/>HTML / JS + LiveKit Client SDK<br/>mic in, voice out, visualizer + transcript"]
    end

    subgraph Vercel["Vercel: hosts the UI and token function"]
        T["/api/token<br/>serverless function"]
    end

    subgraph LK["LiveKit Cloud"]
        R["Real-time room (WebRTC)"]
        A["Voice agent worker<br/>agent.py in a Docker container<br/>persona prompt + tools"]
    end

    G["Google Gemini Live<br/>native-audio model"]
    D[("appointments.json<br/>temporary demo storage")]

    B <-->|"1. request token / receive signed JWT"| T
    T -->|"2. dispatch agent to room"| R
    B <-->|"3. join room, stream audio"| R
    R <-->|"4. audio tracks"| A
    A <-->|"5. realtime speech in / out"| G
    A -->|"6. book_appointment tool call"| D
```

> **Note on step 2:** the token function no longer makes a separate dispatch call. It embeds the agent dispatch inside the signed token (with a unique room per call), so LiveKit sends Maya the moment the caller joins. The token also expires after 10 minutes, and calls are capped at 10 minutes.

### Components

| File | Purpose |
|---|---|
| `Development workflow` | Claude Sonnet 4.6 as the orchestrating model |
| `agent.py` | LiveKit Agent worker — runs Maya, handles audio + tools, enforces the 10-minute call cap, sends the booking card to the page |
| `token_server.py` | Local HTTP server: serves the demo UI, generates JWT tokens (agent dispatch embedded in the token), rate limit + origin check |
| `api/token.mjs` + `lib/guards.mjs` | Vercel serverless token endpoint and its shared rate-limit / origin-check helpers |
| `frontend/index.html` | Browser UI markup |
| `frontend/app.js` | Browser logic: LiveKit call, sound meter, live transcript, typed and tapped questions, appointment card |
| `frontend/helpers.js` | Small pure helpers (error messages, card weekday, call timer), unit tested |
| `frontend/vendor/` | Self-hosted, pinned LiveKit browser SDK |
| `frontend/style.css` | Styles for the demo UI |
| `appointments.json` | Auto-created — stores booked appointments (in-memory equivalent) |
| `.env.local` | API keys (not committed to git) |
| `.env.example` | Safe template for local environment variables |
| `pyproject.toml` | Python dependencies managed by `uv` |
| `tests/` | Node and Python tests (`npm test`, `python -m unittest discover -s tests`) |
| `docs/` | All project documentation, changelog and roadmap (start at `docs/README.md`) |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Agent framework | `livekit-agents >= 1.5.1` |
| LLM / Voice | Google Gemini 3.1 Flash Live Preview (native audio) via `livekit-plugins-google` |
| Voice transport | LiveKit Cloud |
| Token server | Python `http.server` stdlib locally (no FastAPI needed); Vercel serverless function in production |
| Frontend | Vanilla HTML + CSS + JS + LiveKit Client SDK (self-hosted, pinned) |
| Env management | `python-dotenv`, `uv` |

---

## Key Design Decisions

### `Agent` + `AgentSession` Pattern (v1.5.1)

LiveKit Agents v1.5.1 uses a clean composition model:

```python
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

```python
class DentalReceptionist(Agent):
    @llm.function_tool(description="Book a dental appointment")
    async def book_appointment(self, patient_name: str, date: str, time: str) -> str:
        ...
```

Define the tools directly on the agent class and LiveKit will register them automatically.

### Token Server Threading Fix

The token server uses Python's stdlib `HTTPServer` (synchronous), and agent dispatch originally needed `asyncio`, which was solved with a background thread. That extra API call (and the duplicate dispatches it could cause) has since been removed: the dispatch is now **embedded in the signed token**, so LiveKit sends Maya automatically when the caller joins, with no extra round trip:

```python
AccessToken(...).with_room_config(
    RoomConfiguration(agents=[RoomAgentDispatch(agent_name="dental-receptionist")])
)
```

Each call also gets its own unique room, so callers never share a room or hear a stale agent.

---

## Bugs Fixed (vs. Previous Version)

| Bug | Root Cause | Fix |
|---|---|---|
| `ImportError: cannot import name 'MultimodalAgent'` | Class doesn't exist at that import path in v1.5.1 | Use `Agent` from `livekit.agents` instead |
| `AttributeError: llm has no attribute 'ai_callable'` | Decorator was renamed | Use `@llm.function_tool` |
| Agent session not starting | Wrong API: `agent.start(room, participant)` | Use `AgentSession().start(agent=..., room=...)` |
| `agent.say()` not working | Method lives on session, not agent | Use `self.session.say()` in `on_enter()` |
| `asyncio.run()` conflict in HTTP handler | Sync handler can't call `asyncio.run()` if loop already exists | Dispatch in a background `threading.Thread` (later replaced by dispatch embedded in the token) |
| Two Maya voices on one call | All callers shared one room and every token request added another agent dispatch | Unique room per call + dispatch embedded in the token |
| Transcript panel and booking card never appeared | The page listened for messages the agent never sent | Use LiveKit's built-in transcription streams; agent now sends a booking event |
| Slow call start | Mic permission, token fetch and agent dispatch ran one after another | Mic opens in parallel with the token fetch; dispatch moved into the token |
| Docker / Python version mismatch | Dockerfile used Python 3.13 while the project requires `<3.13` | Dockerfile now uses Python 3.12 |

---

## Prerequisites

- Python 3.10–3.12
- [`uv`](https://github.com/astral-sh/uv) (`pip install uv`)
- A [LiveKit Cloud](https://cloud.livekit.io) account (free tier works)
- A [Google AI Studio](https://aistudio.google.com) API key with Gemini access

---

## Release Readiness Audit

### Current Status

| Area | Status | Notes |
|---|---|---|
| Local demo runtime | Pass | The current local demo path is working: frontend loads, `/api/token` issues tokens, and the LiveKit worker can join and speak. |
| GitHub push safety | Pass with guardrails | Safe to push after keeping `.env.local` private and using the new `.gitignore`. `.env.txt` has been sanitized and `.env.example` is the only env template that should be committed. |
| Public demo deployment | Pass | The split deployment is now live: Vercel serves the frontend and `/api/token`, while LiveKit Cloud hosts the voice worker. |

### Known-Good Recovery Baseline

Use this section as the fallback reference if future changes break the demo.

- **Baseline Git commit**: `dfa84f342d30c74aad6595ca9ffd2a40b92cbd84`
- **Public URL**: `https://cordexa-voice-agent.vercel.app/`
- **Vercel project name**: `cordexa-voice-agent`
- **Vercel production deployment status**: `READY`
- **LiveKit Cloud agent ID**: `CA_8F37HRZjfrdP`
- **LiveKit Cloud version**: `v20260328192506`
- **LiveKit Cloud region**: `us-east`
- **LiveKit Cloud status at capture**: `Running`
- **Current live model**: `gemini-3.1-flash-live-preview`
- **Current live voice**: `Sulafat`

What was verified in this baseline:

- the local demo loads at `http://localhost:8080`
- the local `/api/token` endpoint returns a valid token
- the public site loads at `https://cordexa-voice-agent.vercel.app/`
- the public `/api/token` endpoint returns `200` with a valid token
- the LiveKit Cloud worker is deployed and running

Changes since this baseline (faster connection, duplicate-voice fix, transcripts, guardrails, test suite, docs and code reorganization) are documented in `docs/04-changelog/`. Frontend and token changes go live with Vercel; changes to `agent.py` need a LiveKit Cloud worker redeploy.

How to think about future changes from this baseline:

- **UI-only or Vercel token changes**: compare against the public Vercel deployment and redeploy Vercel if needed
- **Prompt, tool, or voice changes in `agent.py`**: compare against the LiveKit Cloud worker state and redeploy LiveKit Cloud if needed
- **Local debugging**: the original local `token_server.py` + `agent.py dev` loop remains the safest sandbox for testing before touching the public demo

### Deployment Shape

- The original single-process local setup was **not** a direct Vercel target because Vercel does not host long-running worker processes like `agent.py dev`.
- The working public setup is now a **split deployment**:
  - **Vercel** hosts the browser UI and the serverless `/api/token` endpoint
  - **LiveKit Cloud** hosts the always-on voice worker
- This keeps the public demo interactive without breaking the local development loop.
- `appointments.json` is still local-file demo storage, so it should be treated as temporary demo-only state rather than durable production storage.

### GitHub Safety Notes

- Keep `.env.local` local only. Do not commit real API keys.
- Rotate any credentials that were ever stored in a shareable scratch file before publishing the repo.
- Do not commit log files, local virtual environments, or runtime data files such as `appointments.json`.
- The new `.gitignore` covers the main local-only artifacts for this project.

### Vercel Public Demo Path

The repo now supports two serving modes:

- **Local development**: `token_server.py` serves `frontend/` and issues `/api/token` locally on `http://localhost:8080`
- **Vercel public demo**: `api/token.mjs` handles `/api/token` as a Vercel Function, while `vercel.json` rewrites `/`, `/style.css`, `/app.js`, `/helpers.js` and `/vendor/livekit-client.umd.js` to the static files in `frontend/`

Required Vercel environment variables:

- `LIVEKIT_URL`
- `LIVEKIT_API_KEY`
- `LIVEKIT_API_SECRET`

Optional guardrail settings: `ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MINUTE` (default 10), `TOKEN_TTL_SECONDS` (default 600).

Because the voice worker now runs on LiveKit Cloud, the Vercel frontend/token deployment does **not** need `GOOGLE_API_KEY`.

### Successful Deployment Notes

How the current public deployment was completed:

- **LiveKit Cloud**
  - Added the LiveKit project to the CLI using the existing project URL, API key, and API secret
  - Ran `lk agent create . --secrets-file .env.local --ignore-empty-secrets --silent --yes --region us-east`
  - LiveKit generated `livekit.toml`, `Dockerfile`, and `.dockerignore`
  - The agent worker is running in `us-east`
- **Vercel**
  - Imported the GitHub repository
  - Added `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` as environment variables
  - Used `vercel.json` rewrites plus `api/token.mjs` for the public demo route
  - Verified the deployed site at `https://cordexa-voice-agent.vercel.app/`

---

## Setup

### 1. Clone & install dependencies

```bash
cd cordexa-voice-agent
py -m uv sync
```

### 2. Configure environment

Create `.env.local` (already exists in this repo):

```env
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_api_key
LIVEKIT_API_SECRET=your_api_secret
GOOGLE_API_KEY=your_google_api_key
```

Optional settings (defaults shown in `.env.example`): `MAX_CALL_SECONDS` (600), `MODEL_NAME`, `FALLBACK_MODEL`, `ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MINUTE`, `TOKEN_TTL_SECONDS`.

### 3. Run (two terminals)

**Terminal 1 — Token Server & Frontend:**
```bash
py -m uv run token_server.py
```

**Terminal 2 — Agent Worker:**
```bash
py -m uv run agent.py dev
```

### 4. Open the demo

Navigate to **http://localhost:8080**, click **Call Maya**, and speak to Maya.

---

## Quick Local Run Commands

If you just want to run the demo locally from the project root, these are the exact commands to use.

### First time setup

```powershell
cd d:\cordexa-voice-agent
py -m uv sync
```

### Start the local frontend + token server

Open a PowerShell window and run:

```powershell
cd d:\cordexa-voice-agent
py -m uv run token_server.py
```

### Start the local Maya worker

Open a second PowerShell window and run:

```powershell
cd d:\cordexa-voice-agent
py -m uv run agent.py dev
```

### Open the local demo

Open this URL in your browser:

```text
http://localhost:8080
```

### Test a different voice locally

If you want to test a different voice without changing the public deployment:

1. Change `VOICE_NAME` in `agent.py`
2. Save the file
3. Restart the local worker command:

```powershell
cd d:\cordexa-voice-agent
py -m uv run agent.py dev
```

This only affects the local test flow until the worker is redeployed to LiveKit Cloud.

---

## How the Call Flow Works

```
1. Browser clicks "Call Maya"
2. Browser fetches GET /api/token (and opens the microphone in parallel)
3. token_server.py (local) or api/token.mjs (Vercel):
   a. Checks rate limit and origin
   b. Issues a signed 10-minute LiveKit JWT for identity "patient-xxxxxx"
      with a unique room (reception-xxxxxx) and the Maya dispatch embedded
4. Browser connects to its LiveKit room using the JWT
5. LiveKit sends the dispatch to the agent.py worker as the caller joins
6. agent.py:
   a. ctx.connect() — joins the room
   b. Creates DentalReceptionist + AgentSession
   c. session.start() — begins the Gemini Realtime session
   d. wait_for_participant() — confirms the browser user is present
   e. generate_reply() → Maya greets the caller
   f. Starts a timer that ends the call after MAX_CALL_SECONDS (10 minutes)
7. Audio streams bidirectionally via LiveKit WebRTC
8. If Maya calls book_appointment():
   a. `DentalReceptionist.book_appointment()` runs
   b. Appointment saved to appointments.json
   c. Booking event sent to the browser → "Appointment Booked" card
   d. Returns confirmation string → Maya speaks it aloud
```

---

## File: `appointments.json`

Auto-created on first booking. Example content:

```json
[
  {
    "id": "CDX-1A2B3C",
    "name": "John Smith",
    "time": "Tuesday, March 3 at 2 PM",
    "start": "2026-03-03T14:00"
  }
]
```

---

## Extending the Demo

| Goal | Where to change |
|---|---|
| Change Maya's personality | `INSTRUCTIONS` string in `agent.py` |
| Change voice | `VOICE_NAME` in `agent.py` — current live voice is `Sulafat` |
| Add more tools | Add methods directly to `DentalReceptionist` with `@llm.function_tool` |
| Use a real database | Replace `appointments.json` logic in `book_appointment()` |
| Send bookings to a CRM or Google Sheet | Call it from `book_appointment()`; options and security notes in `docs/05-roadmap/crm-integration-ideas.md` (the earlier n8n plan is retired) |
| Send to production | Rate limiting, origin check and a 10-minute call cap are included; add user auth and a durable database |

---

## Troubleshooting

| Symptom | Likely Cause | Solution |
|---|---|---|
| `401 Unauthorized` from LiveKit | JWT missing `room_create=True` | Already fixed — token_server grants `room_create` |
| Agent doesn't join after clicking Call Maya | Agent worker not running | Run `py -m uv run agent.py dev` in a separate terminal |
| `ImportError` on agent startup | Wrong livekit-agents version | Run `py -m uv sync` to reinstall |
| No audio from Maya | Gemini API key invalid or quota exceeded | Check `GOOGLE_API_KEY` in `.env.local` |
| `GOOGLE_API_KEY` not picked up | Agent uses env var directly | The `google.realtime.RealtimeModel` reads `GOOGLE_API_KEY` automatically |
| Two Maya voices | Two workers share an agent name | Local runs use `dental-receptionist-local`; check for an `AGENT_NAME` override |
| Local page: "Maya didn’t pick up" | `agent.py dev` is not running (the local page no longer uses the cloud worker) | Start it, or set `AGENT_NAME=dental-receptionist` to test against the cloud worker |
| "Too many attempts" message | Per-IP rate limit (HTTP 429) | Wait a minute, or raise `RATE_LIMIT_PER_MINUTE` |
| Call ends after 10 minutes | Built-in cost cap | Change `MAX_CALL_SECONDS` |

---

## Edge Case Testing Checklist

Use this checklist before pushing or demoing:

| Scenario | Expected behavior | Current status |
|---|---|---|
| Missing `.env.local` values | `/api/token` should return a clear 500 misconfiguration error instead of silently failing | Covered |
| Agent worker not running | Frontend connects to LiveKit but Maya never joins; operator should see the worker-side issue in logs | Covered operationally, but still a manual dependency |
| Browser microphone denied, missing or in use | Page names the problem, says how to fix it, and offers to continue without a microphone | Covered |
| Invalid or exhausted Google API key | Maya should fail to speak; check worker logs for model/auth errors | Covered operationally via logs |
| Invalid LiveKit credentials | `/api/token` or agent dispatch fails fast with a server-side error | Covered |
| Duplicate bookings | Maya refuses a time within an hour of another booking and offers free ones; changing the time during a call frees the old slot | Covered per worker (storage is a local file) |
| Corrupted `appointments.json` | Loader falls back to an empty list rather than crashing startup | Covered |
| Network drop during call | Page shows "reconnecting" / "reconnected", or explains that the connection dropped | Covered |
| Maya never joins | After 20 seconds the call ends with "Maya didn’t pick up" and the microphone is released | Covered |
| Too many token requests | `/api/token` returns 429 and the page shows a wait message | Covered |
| Very long call | Maya wraps up and the call ends at `MAX_CALL_SECONDS` | Covered (needs a worker redeploy on LiveKit Cloud) |
| Repeated connect/disconnect clicks | UI should return to a stable state; connecting can be cancelled | Covered |

---

## Error Handling Measures

Current safeguards already in the code:

- `token_server.py` validates that required LiveKit env vars exist before issuing tokens.
- Token endpoints rate-limit per IP, reject unknown origins, issue short-lived tokens and hide internal error details from the browser.
- `agent.py` handles missing or malformed `appointments.json` by falling back to an empty list.
- Frontend connection failures update the status text instead of leaving the UI in a silent failure state (mic blocked, rate limited, Maya late, reconnecting).
- Frontend disconnect handling removes stale audio elements and restores the idle button state.

Known gaps to keep in mind:

- There is no retry/backoff logic yet for realtime model startup; an optional `FALLBACK_MODEL` is retried once if the primary model fails to start.
- Gemini quota errors are visible only in worker logs.
- `appointments.json` writes are single-file demo writes, not concurrent or durable production storage.
- A small local test suite exists (`npm test` and `python -m unittest discover -s tests`), but there is no CI pipeline yet and call audio is still verified manually.
- The Vercel rate limiter is per serverless instance (best effort, not a global cap); set spending limits with Google and LiveKit as the real cost backstop.

---

*Built with Claude Sonnet 4.6 · LiveKit Agents v1.5.1 · Google Gemini 3.1 Flash Live Preview · March 2026 · Updated December 2026*
