# Project Handoff: Cordexa Dental AI Voice Receptionist

## 0. Latest Progress Log

### 2026-03-28 16:21:47 -04:00
- Declared the current state as the known-good recovery baseline for future work.
- **Baseline Git commit**: `dfa84f342d30c74aad6595ca9ffd2a40b92cbd84`
- **Public demo URL**: `https://cordexa-voice-agent.vercel.app/`
- **LiveKit Cloud worker**:
  - agent ID: `CA_8F37HRZjfrdP`
  - version: `v20260328192506`
  - region: `us-east`
  - status at capture: `Running`
- This is the exact state future agentic coding work should treat as the fallback point if a later change breaks prompt behavior, voice quality, local flow, Vercel hosting, or LiveKit deployment.

### 2026-03-28 15:59:24 -04:00
- Public deployment is now working successfully.
- **Vercel**: `https://cordexa-voice-agent.vercel.app/` is live and serving the browser UI plus the production `/api/token` endpoint.
- **LiveKit Cloud**: the deployed voice worker is running successfully in `us-east`.
- Verified the public deployment end to end: site load succeeded, `/api/token` returned `200`, and the deployment path now supports a real browser session against the cloud worker.
- Local development remains intact. `token_server.py` and the local worker path still work for future debugging and iteration.
- Added a new non-technical stakeholder document: `CLIENT_DEMO_OVERVIEW.md`.

### 2026-03-28 15:36:36 -04:00
- Added a Vercel-safe public demo path without changing the working local Python demo path.
- Created `api/token.mjs` for Vercel serverless token minting and agent dispatch.
- Added `vercel.json` rewrites so Vercel can serve the existing `frontend/` files without moving them.
- Smoke-tested the new Vercel token handler against the active LiveKit project and confirmed the old local `token_server.py` path still works.
- LiveKit Cloud agent deployment is complete and running; Vercel env setup is the remaining step before the public browser demo is live.

### 2026-03-28 14:37:40 -04:00
- Updated the UI accent color to a lighter pastel blue for the logo tile, the `AI Voice Receptionist` heading, and the idle `Start Call` button.
- Maya's active voice is now `Sulafat`, which is warmer and more natural than the earlier `Vindemiatrix` baseline.
- Added repo safety guardrails for GitHub: `.gitignore`, a safe `.env.example`, and a sanitized `.env.txt`.
- Completed a release-readiness audit. The local demo is stable, but the current long-running worker + local file storage architecture is not a direct production fit for Vercel.

### 2026-03-28 14:08:30 -04:00
- Fixed the blocking room-join issue. The frontend no longer stalls on "Connected -- waiting for Maya..." because the LiveKit worker now boots correctly and joins the room.
- Replaced the broken mixed API implementation with the working `Agent` + `AgentSession` + `google.realtime.RealtimeModel` flow in `agent.py`.
- Confirmed end-to-end demo success locally: token issuance, agent dispatch, remote participant join, audio subscription, and appointment tool execution.
- Upgraded Maya from the older Gemini Live configuration to `gemini-3.1-flash-live-preview`.
- Switched Maya's initial Gemini 3.1 voice baseline to `Vindemiatrix`, which was a gentler and more receptionist-friendly option than `Puck`.
- No further demo changes requested yet. Next pass should focus only on voice refinement and polish.

### Voice Refinement Shortlist

Google documents that Gemini Live native-audio models can use the same prebuilt voice set as Gemini TTS. Based on the official voice descriptors, these are the strongest candidates for a more natural receptionist demo:

- `Sulafat` -- Warm. Current choice. The most human and welcoming option tested so far.
- `Vindemiatrix` -- Gentle. Soft, polished, and calm; the safest fallback if `Sulafat` feels too expressive.
- `Achird` -- Friendly. A good option if we want Maya to sound more approachable without becoming too bubbly.
- `Achernar` -- Soft. Slightly softer and more delicate; useful if `Vindemiatrix` still feels too firm.
- `Despina` -- Smooth. Controlled and polished; a good fit if we want a cleaner premium-clinic voice.
- `Algieba` -- Smooth. Similar to `Despina`, but worth A/B testing for a slightly different texture.
- `Aoede` -- Breezy. More airy and relaxed; could sound natural, but may be a bit casual for a receptionist.
- `Gacrux` -- Mature. More adult and grounded; useful if we want Maya to sound more seasoned and less youthful.

## 1. Project Overview
This project is a high-fidelity prototype of an AI Voice Receptionist named **Maya**, designed for a dental clinic. It uses **LiveKit Agents v1.5.1** and **Google Gemini 3.1 Flash Live Preview** for native audio interaction.

- **Primary Goal**: Answer patient questions and book appointments into a local JSON database.
- **Tech Stack**:
    - **Backend**: Python (HTTPServer for token generation and file serving).
    - **Agent AI**: Python (LiveKit Agents framework + Google plugin).
    - **Frontend**: Vanilla JavaScript + LiveKit Client SDK.
    - **Storage**: `appointments.json` (Mock DB).

## 2. Architecture Details

### 2.1 Backend (`token_server.py`)
- Serves the `frontend/` directory at `http://localhost:8080`.
- Endpoint `/api/token`: Generates LiveKit JWTs with `room_join` and `room_create` permissions.
- **Concurrency Fix**: Uses a background `threading.Thread` to dispatch the agent when a token is requested, avoiding `asyncio` event loop conflicts with the synchronous `HTTPServer`.

### 2.2 Agent (`agent.py`)
- Uses the **v1.5.1 stable API**.
- **Model**: `google.realtime.RealtimeModel` (`gemini-3.1-flash-live-preview`).
- **Voice**: `Sulafat` (current live voice for a warmer receptionist tone).
- **Session**: `AgentSession` manages the WebRTC loop.
- **Tools**: `book_appointment` and `check_availability` are defined directly on the agent with `@llm.function_tool`.

### 2.3 Frontend (`frontend/index.html`)
- Connects to the LiveKit Cloud room.
- Automatically publishes a microphone track upon joining.
- Listens for `ParticipantConnected` to signal Maya's arrival.

## 3. Current State & Known Issues

### 3.1 Local Demo Status
- **Current Status**: Working locally.
- **Verified Flow**: Frontend load, token issuance, agent dispatch, Maya room join, remote audio subscription, and appointment booking all succeeded in the latest working pass.

### 3.2 Public Demo Status
- **Current Status**: Working publicly.
- **Public URL**: `https://cordexa-voice-agent.vercel.app/`
- **Deployment Shape**:
  - Vercel serves the browser UI and the serverless token endpoint
  - LiveKit Cloud hosts the running voice worker
- **Verified Flow**: Public site load and production token generation both succeeded after deployment.

### 3.3 Known-Good Recovery Baseline
- **Baseline Git commit**: `dfa84f342d30c74aad6595ca9ffd2a40b92cbd84`
- **LiveKit agent ID**: `CA_8F37HRZjfrdP`
- **LiveKit version**: `v20260328192506`
- **LiveKit region**: `us-east`
- **Live model**: `gemini-3.1-flash-live-preview`
- **Live voice**: `Sulafat`
- **Public baseline behavior**:
  - site loads
  - public `/api/token` returns `200`
  - deployed worker is running
- **Local baseline behavior**:
  - local frontend loads
  - local `/api/token` works
  - local worker path remains available for testing

### 3.4 GitHub Push Safety
- `.gitignore` now excludes local secrets, logs, the virtual environment, and `appointments.json`.
- `.env.txt` has been sanitized and should be treated as a reference file only.
- `.env.example` is now the safe file to commit and share.
- Any credentials previously stored in shareable scratch files should be rotated before public publication.

### 3.5 Deployment Note
- The original single-process local architecture was not a direct Vercel target.
- The working solution is the split deployment that is now live:
  - **Vercel** for the UI and token endpoint
  - **LiveKit Cloud** for the always-on worker
- This keeps the public demo working without sacrificing the local development flow.

### 3.6 Dependency Warning
- The working code path now matches the installed dependencies, but future changes should continue to stay aligned with `livekit-agents[google] >= 1.5.1`.

## 4. Setup Instructions for Next Agent
1.  **Environment**: Create `.env.local` with:
    ```bash
    LIVEKIT_URL=wss://...
    LIVEKIT_API_KEY=...
    LIVEKIT_API_SECRET=...
    GOOGLE_API_KEY=...
    ```
2.  **Install Dependencies**:
    `py -m uv sync`
3.  **Run Worker**:
    `py -m uv run agent.py dev`
4.  **Run Server**:
    `py -m uv run token_server.py`
5.  **Access**: Open `http://localhost:8080` and click "Start Call".

## 5. Next Implementation Steps
1.  **Demo Polish**: Improve user-facing error states such as mic-denied, worker-unavailable, or token-generation failures.
2.  **N8N Integration**: (Optional) Uncomment the webhook logic in `agent.py` to sync appointments to an external CRM.
3.  **Persistence Upgrade**: Replace `appointments.json` with durable scheduling or CRM storage if the prototype moves forward.
