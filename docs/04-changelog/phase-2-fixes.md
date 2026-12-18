# Phase 2: Fix What's Broken

Date: 2026-12-18

## Changes

### 1. Live transcripts now work (`frontend/index.html`)
Before: the page listened for a custom `transcript` data message that the agent never sent, so the
Conversation panel never appeared.
Now: the page reads LiveKit's built-in `lk.transcription` text streams (published automatically by
the agent session). Caller speech shows as "You", Maya's as "Maya", and each bubble fills in live.
Text is inserted with `textContent` (no HTML injection).

### 2. Booking confirmation card now works (`agent.py`)
Before: nothing ever sent the `booking_confirmation` message, so "Appointment Booked!" never showed.
Now: after a successful `book_appointment`, the agent publishes a `booking_confirmation` data message
(topic `booking`) with booking ID (`CDX-XXXXXX`), patient name and time. Publishing is best effort: if
it fails, the booking and Maya's spoken confirmation are unaffected.

### 3. Dockerfile / Python version mismatch (`Dockerfile`)
Before: Dockerfile used Python 3.13 while `pyproject.toml` requires `>=3.10,<3.13`.
Now: Python 3.12 (matches your local `.venv`, 3.12.13). This should remove the need for the
temporary-workspace workaround on deploy, but it has not been tested with a real cloud build.

### 4. Cleanup
- Deleted `test_lib.py` and `test_lib_2.py` (leftover library probes, not tests).
- Added `.Rhistory` to `.gitignore` (file itself left in place).
- `clinic_data.py` kept, since the docs and deploy notes reference it, but marked in its docstring as
  not used by the live agent. It is reference data for Phase 3 (n8n booking).

### Already done in Phase 1
`room.startAudio()` (autoplay unlock for Safari/iOS).

## Not changed
Prompt, voice, model, the tool behaviour and spoken confirmations, token endpoints, n8n files.

## Testing
- `agent.py` imports; the dev worker auto-reloaded and re-registered without errors.
- Not tested live: transcripts and the booking card need a real call. Try: start a call, speak, then
  ask Maya to book "John Smith, Tuesday at 2 PM".
  Expect: the Conversation panel fills in, and the green "Appointment Booked!" card appears.
- If transcripts show only Maya's lines or look duplicated, tell me: how Gemini Live streams the
  caller's transcription may need a small adjustment on the page.

## Deploy notes
Frontend changes go live with Vercel. The `agent.py` booking event needs a LiveKit Cloud worker
redeploy (cloud worker still runs the old code until then).
