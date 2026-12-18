# Project Handoff: Cordexa Dental AI Voice Receptionist

> **Docs moved:** see [docs index](../README.md). **n8n retired (2026-12-18):** the n8n server is no longer available, so the n8n booking orchestrator and the 'Manual n8n Test Guide' (section 4) are historical only. Replacement ideas: [CRM / Sheets integration ideas](../05-roadmap/crm-integration-ideas.md).


## 0. Latest Progress Log

### 2026-03-29 15:00:48 -04:00

-   Created a brand-new independent n8n workflow named `Cordexa Dental Booking Orchestrator v1`.
-   **n8n workflow ID**: `[redacted]`
-   **Production webhook path**: `cordexa-dental-booking-v1`
-   **Supported actions**:
    -   `setup`
    -   `book`
    -   `lookup`
    -   `cancel`
-   Successfully activated the workflow in n8n and verified the production webhook with a live `setup` call.
-   The `setup` action successfully created a dedicated booking ledger Google Sheet:
    -   sheet ID: `[redacted]`
    -   sheet URL: `[redacted]`
-   Moved the generated local n8n artifacts into a dedicated repo folder so they stay separate from Maya:
    -   `n8n/workflow/`
    -   `n8n/scripts/`
    -   `n8n/api-responses/`
    -   `n8n/scratch/`
-   Confirmed this work is completely independent from Maya right now:
    -   no changes were made to `agent.py`
    -   no changes were made to `token_server.py`
    -   no changes were made to the Vercel token endpoint
    -   no changes were made to the public or local working voice demo flow

### 2026-03-28 17:07:10 -04:00

-   Pushed the current working build to GitHub at commit `2b2760b10d8d198e9915c3381f03643f52cbd0ff`.
-   Redeployed the LiveKit Cloud worker successfully.
-   **LiveKit Cloud worker**:
    -   agent ID: `CA_8F37HRZjfrdP`
    -   version: `v20260328210208`
    -   region: `us-east`
    -   status after deploy verification: `Running`
-   Re-verified production successfully:
    -   `https://cordexa-voice-agent.vercel.app/` loads
    -   public `/api/token` returns `200`
    -   token response still points to `wss://cordexa-z8sn480x.livekit.cloud`
-   Deployment issue encountered:
    -   after the Vercel root `package.json` was added, the LiveKit CLI auto-detected the repo as a Node agent and refused to deploy the Python worker
-   Safe workaround used:
    -   created a temporary Python-only deploy workspace with the worker files
    -   deployed from that workspace
    -   removed the temporary folder immediately after the deploy completed

### 2026-03-28 16:21:47 -04:00

-   Declared the current state as the known-good recovery baseline for future work.
-   **Baseline Git commit**: `dfa84f342d30c74aad6595ca9ffd2a40b92cbd84`
-   **Public demo URL**: `https://cordexa-voice-agent.vercel.app/`
-   **LiveKit Cloud worker**:
    -   agent ID: `CA_8F37HRZjfrdP`
    -   version: `v20260328192506`
    -   region: `us-east`
    -   status at capture: `Running`
-   This is the exact state future agentic coding work should treat as the fallback point if a later change breaks prompt behavior, voice quality, local flow, Vercel hosting, or LiveKit deployment.

### 2026-03-28 15:59:24 -04:00

-   Public deployment is now working successfully.
-   **Vercel**: `https://cordexa-voice-agent.vercel.app/` is live and serving the browser UI plus the production `/api/token` endpoint.
-   **LiveKit Cloud**: the deployed voice worker is running successfully in `us-east`.
-   Verified the public deployment end to end: site load succeeded, `/api/token` returned `200`, and the deployment path now supports a real browser session against the cloud worker.
-   Local development remains intact. `token_server.py` and the local worker path still work for future debugging and iteration.
-   Added a new non-technical stakeholder document: `docs/01-overview/client-demo-overview.md`.

### 2026-03-28 15:36:36 -04:00

-   Added a Vercel-safe public demo path without changing the working local Python demo path.
-   Created `api/token.mjs` for Vercel serverless token minting and agent dispatch.
-   Added `vercel.json` rewrites so Vercel can serve the existing `frontend/` files without moving them.
-   Smoke-tested the new Vercel token handler against the active LiveKit project and confirmed the old local `token_server.py` path still works.
-   LiveKit Cloud agent deployment is complete and running; Vercel env setup is the remaining step before the public browser demo is live.

### 2026-03-28 14:37:40 -04:00

-   Updated the UI accent color to a lighter pastel blue for the logo tile, the `AI Voice Receptionist` heading, and the idle `Start Call` button.
-   Maya's active voice is now `Sulafat`, which is warmer and more natural than the earlier `Vindemiatrix` baseline.
-   Added repo safety guardrails for GitHub: `.gitignore`, a safe `.env.example`, and a sanitized `.env.txt`.
-   Completed a release-readiness audit. The local demo is stable, but the current long-running worker + local file storage architecture is not a direct production fit for Vercel.

### 2026-03-28 14:08:30 -04:00

-   Fixed the blocking room-join issue. The frontend no longer stalls on "Connected -- waiting for Maya..." because the LiveKit worker now boots correctly and joins the room.
-   Replaced the broken mixed API implementation with the working `Agent` + `AgentSession` + `google.realtime.RealtimeModel` flow in `agent.py`.
-   Confirmed end-to-end demo success locally: token issuance, agent dispatch, remote participant join, audio subscription, and appointment tool execution.
-   Upgraded Maya from the older Gemini Live configuration to `gemini-3.1-flash-live-preview`.
-   Switched Maya's initial Gemini 3.1 voice baseline to `Vindemiatrix`, which was a gentler and more receptionist-friendly option than `Puck`.
-   No further demo changes requested yet. Next pass should focus only on voice refinement and polish.

### Voice Refinement Shortlist

Google documents that Gemini Live native-audio models can use the same prebuilt voice set as Gemini TTS. Based on the official voice descriptors, these are the strongest candidates for a more natural receptionist demo:

-   `Sulafat` -- Warm. Current choice. The most human and welcoming option tested so far.
-   `Vindemiatrix` -- Gentle. Soft, polished, and calm; the safest fallback if `Sulafat` feels too expressive.
-   `Achird` -- Friendly. A good option if we want Maya to sound more approachable without becoming too bubbly.
-   `Achernar` -- Soft. Slightly softer and more delicate; useful if `Vindemiatrix` still feels too firm.
-   `Despina` -- Smooth. Controlled and polished; a good fit if we want a cleaner premium-clinic voice.
-   `Algieba` -- Smooth. Similar to `Despina`, but worth A/B testing for a slightly different texture.
-   `Aoede` -- Breezy. More airy and relaxed; could sound natural, but may be a bit casual for a receptionist.
-   `Gacrux` -- Mature. More adult and grounded; useful if we want Maya to sound more seasoned and less youthful.

## 1. Project Overview

This project is a high-fidelity prototype of an AI Voice Receptionist named **Maya**, designed for a dental clinic. It uses **LiveKit Agents v1.5.1** and **Google Gemini 3.1 Flash Live Preview** for native audio interaction.

-   **Primary Goal**: Answer patient questions and book appointments into a local JSON database.
-   **Tech Stack**:
    -   **Backend**: Python (HTTPServer for token generation and file serving).
    -   **Agent AI**: Python (LiveKit Agents framework + Google plugin).
    -   **Frontend**: Vanilla JavaScript + LiveKit Client SDK.
    -   **Storage**: `appointments.json` (Mock DB).

## 2. Architecture Details

### 2.0 Visual Architecture

The diagram below shows the current end-to-end system shape, including both the local development token path and the public Vercel token path.

![Cordexa voice agent architecture (v3, Dec 2026)](../assets/voice_agent_architecture_v3.png)

### 2.0B Future Integration Architecture

The diagram below shows the intended future shape once Maya is wired into the new n8n workflow layer. This is a planning diagram only. It does **not** mean Maya is already connected to n8n today.

```mermaid
flowchart TD
    Caller[Patient / Caller] --> Browser[Browser UI]
    Browser --> Token[Vercel /api/token]
    Token --> LiveKit[LiveKit Cloud Room]
    LiveKit --> Maya[Python Voice Worker / Maya]
    Maya <--> Gemini[Google Gemini Live]

    Maya --> Decide{Intent}
    Decide -->|Book| BookTool[create_booking tool]
    Decide -->|Lookup| LookupTool[lookup_booking tool]
    Decide -->|Cancel| CancelTool[cancel_booking tool]
    Decide -->|Reschedule| RescheduleTool[reschedule_booking tool]

    BookTool --> N8N[n8n Webhook Workflow]
    LookupTool --> N8N
    CancelTool --> N8N
    RescheduleTool --> N8N

    N8N --> Verify[Validate caller data]
    Verify --> Calendar[Google Calendar]
    Verify --> Sheets[Google Sheets]
    Verify --> Email[Confirmation / cancellation email]

    Calendar --> Result[Structured result back to Maya]
    Sheets --> Result
    Email --> Result

    Result --> Maya
    Maya --> Caller
```

### 2.1 Backend (`token_server.py`)

-   Serves the `frontend/` directory at `http://localhost:8080`.
-   Endpoint `/api/token`: Generates LiveKit JWTs with `room_join` and `room_create` permissions.
-   **Concurrency Fix**: Uses a background `threading.Thread` to dispatch the agent when a token is requested, avoiding `asyncio` event loop conflicts with the synchronous `HTTPServer`.

### 2.2 Agent (`agent.py`)

-   Uses the **v1.5.1 stable API**.
-   **Model**: `google.realtime.RealtimeModel` (`gemini-3.1-flash-live-preview`).
-   **Voice**: `Sulafat` (current live voice for a warmer receptionist tone).
-   **Session**: `AgentSession` manages the WebRTC loop.
-   **Tools**: `book_appointment` and `check_availability` are defined directly on the agent with `@llm.function_tool`.

### 2.3 Frontend (`frontend/index.html`)

-   Connects to the LiveKit Cloud room.
-   Automatically publishes a microphone track upon joining.
-   Listens for `ParticipantConnected` to signal Maya's arrival.

## 3. Current State & Known Issues

### 3.1 Local Demo Status

-   **Current Status**: Working locally.
-   **Verified Flow**: Frontend load, token issuance, agent dispatch, Maya room join, remote audio subscription, and appointment booking all succeeded in the latest working pass.

### 3.2 Public Demo Status

-   **Current Status**: Working publicly.
-   **Public URL**: `https://cordexa-voice-agent.vercel.app/`
-   **Deployment Shape**:
    -   Vercel serves the browser UI and the serverless token endpoint
    -   LiveKit Cloud hosts the running voice worker
-   **Verified Flow**: Public site load and production token generation both succeeded after deployment.

### 3.3 Known-Good Recovery Baseline

-   **Baseline Git commit**: `2b2760b10d8d198e9915c3381f03643f52cbd0ff`
-   **LiveKit agent ID**: `CA_8F37HRZjfrdP`
-   **LiveKit version**: `v20260328210208`
-   **LiveKit region**: `us-east`
-   **Live model**: `gemini-3.1-flash-live-preview`
-   **Live voice**: `Sulafat`
-   **Public baseline behavior**:
    -   site loads
    -   public `/api/token` returns `200`
    -   deployed worker is running
-   **Local baseline behavior**:
    -   local frontend loads
    -   local `/api/token` works
    -   local worker path remains available for testing

### 3.4 GitHub Push Safety

-   `.gitignore` now excludes local secrets, logs, the virtual environment, and `appointments.json`.
-   `.env.txt` has been sanitized and should be treated as a reference file only.
-   `.env.example` is now the safe file to commit and share.
-   Any credentials previously stored in shareable scratch files should be rotated before public publication.

### 3.5 Deployment Note

-   The original single-process local architecture was not a direct Vercel target.
-   The working solution is the split deployment that is now live:
    -   **Vercel** for the UI and token endpoint
    -   **LiveKit Cloud** for the always-on worker
-   This keeps the public demo working without sacrificing the local development flow.
-   Important deploy caveat: once the repo gained a root `package.json` for Vercel, the LiveKit CLI started auto-detecting the repo as a Node agent.
-   Safe operational workaround: deploy the worker from a temporary Python-only workspace rather than changing the repo structure.

### 3.6 Dependency Warning

-   The working code path now matches the installed dependencies, but future changes should continue to stay aligned with `livekit-agents[google] >= 1.5.1`.

### 3.7 n8n Status

-   A new standalone n8n workflow now exists for future appointment orchestration.
-   **Workflow name**: `Cordexa Dental Booking Orchestrator v1`
-   **Workflow ID**: `[redacted]`
-   **Webhook URL**: `https://n8n.n8ncordexa.dev/webhook/cordexa-dental-booking-v1`
-   **Current status**:
    -   created
    -   activated
    -   `setup` action verified successfully
-   **Important boundary**:
    -   Maya is **not** connected to this workflow yet
    -   the current production demo still uses the existing local JSON booking flow
    -   n8n is ready to be tested independently before any Maya wiring happens

## 4. Manual n8n Test Guide

This is the easiest way to manually test the new n8n workflow without touching Maya.

### 4.1 What You Need

-   The workflow should remain active in n8n.
-   Use this production webhook URL:
    -   `https://n8n.n8ncordexa.dev/webhook/cordexa-dental-booking-v1`
-   Use any tool you like for POST requests:
    -   Postman
    -   Bruno
    -   Hoppscotch
    -   Windows PowerShell

### 4.2 Test Order

Run the tests in this order:

1.  `setup`
2.  `book`
3.  `lookup`
4.  `cancel`

That order matters because `setup` creates and saves the sheet configuration used by the later actions.

### 4.3 Test 1: Setup

Send this JSON body:

```json
{
  "action": "setup"
}
```

Expected result:

-   `success: true`
-   `status: configured` or `status: already_configured`
-   a `booking_sheet_id`
-   a `booking_sheet_url`

### 4.4 Test 2: Book an Appointment

Send this JSON body:

```json
{
  "action": "book",
  "patient_name": "Sarah Patel",
  "patient_email": "sarah.patel@example.com",
  "patient_phone": "5551234567",
  "service": "Dental cleaning",
  "start": "2026-04-02T14:00:00-04:00",
  "end": "2026-04-02T14:30:00-04:00",
  "timezone": "America/New_York",
  "notes": "First-time patient",
  "request_source": "manual-test"
}
```

Expected result:

-   `success: true`
-   `status: confirmed`
-   a `booking_id`
-   a `calendar_event_id`
-   the appointment added to Google Calendar
-   a new row added to the Google Sheet
-   a confirmation email sent through Gmail

### 4.5 Test 3: Lookup an Appointment

Use the `booking_id` returned from the booking test, or look up by email.

Example by booking ID:

```json
{
  "action": "lookup",
  "booking_id": "PASTE_BOOKING_ID_HERE"
}
```

Example by email:

```json
{
  "action": "lookup",
  "patient_email": "sarah.patel@example.com"
}
```

Expected result:

-   `success: true`
-   `status: found`
-   one or more matching appointments in the `appointments` array

### 4.6 Test 4: Cancel an Appointment

Use the same `booking_id` from the booking test.

```json
{
  "action": "cancel",
  "booking_id": "PASTE_BOOKING_ID_HERE",
  "request_source": "manual-test"
}
```

Expected result:

-   `success: true`
-   `status: canceled`
-   the Google Calendar event removed
-   a cancellation row added to the Google Sheet
-   a cancellation email sent

### 4.7 Simple PowerShell Example

If you want a quick Windows test, this is the easiest pattern:

```powershell
$body = @{
  action = "setup"
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "https://n8n.n8ncordexa.dev/webhook/cordexa-dental-booking-v1" `
  -ContentType "application/json" `
  -Body $body
```

Then replace the JSON body with the `book`, `lookup`, or `cancel` examples above.

### 4.8 If Something Looks Wrong

The most useful checks are:

-   confirm the workflow is still active in n8n
-   confirm the webhook URL is exactly correct
-   check whether the Google Calendar event was created
-   check whether the Google Sheet received a row
-   check whether Gmail sent the email
-   compare the webhook response JSON with the expected result above

## 5. Setup Instructions for Next Agent

1.  **Environment**: Create `.env.local` with: `bash     LIVEKIT_URL=wss://...     LIVEKIT_API_KEY=...     LIVEKIT_API_SECRET=...     GOOGLE_API_KEY=...`
2.  **Install Dependencies**: `py -m uv sync`
3.  **Run Worker**: `py -m uv run agent.py dev`
4.  **Run Server**: `py -m uv run token_server.py`
5.  **Access**: Open `http://localhost:8080` and click "Start Call".

## 6. Next Implementation Steps

1.  **Demo Polish**: Improve user-facing error states such as mic-denied, worker-unavailable, or token-generation failures.
2.  **n8n Integration**: Once manual n8n testing is complete, wire Maya's future booking, lookup, cancel, and reschedule tools to the standalone n8n webhook.
3.  **Persistence Upgrade**: Replace `appointments.json` with durable scheduling or CRM storage if the prototype moves forward.
