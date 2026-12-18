# Phase 1: Connection Speed and Duplicate Voice Fix

Date: 2026-12-18

## Goals
1. Cut the time from "Start Call" to hearing Maya.
2. Fix the "two voices" problem.
3. Do not break the existing local or Vercel demo.

## Root cause of the two voices
Every caller used the same fixed room (`reception-room`), and each `/api/token` request created a new
agent dispatch. If the room was still alive from a previous call (rooms stay open about 20 seconds
after the last person leaves) or the page was reloaded, a second Maya was dispatched into the same
room, so both agents spoke. Callers could also end up in the same room as each other.

## Changes

### Token endpoints (`api/token.mjs`, `token_server.py`)
- **Unique room per call**: `reception-<random>` (local: `reception-room-<random>`). Callers never
  share a room, and an old agent can never join a new call.
- **Agent dispatch moved into the token** (`RoomConfiguration` + `RoomAgentDispatch`). LiveKit
  sends Maya the moment the caller joins. Removed the separate `createDispatch` API call, which was
  awaited on the Vercel critical path and was the source of the duplicate dispatches.
- Local `token_server.py` no longer spawns a dispatch thread; the old `dispatch_agent_sync` helper
  is left in the file but is unused.

### Frontend (`frontend/index.html`, `vercel.json`)
- **Mic and token in parallel**: the microphone is opened while the token is fetched, then published
  after joining. Previously the permission prompt and device startup happened after joining.
- `room.prepareConnection()` warms the connection before the join.
- **Self-hosted, pinned `livekit-client` 2.15.4** (`frontend/livekit-client.umd.js`) instead of an
  unpinned unpkg CDN script; added a preload hint and a Vercel rewrite for it.
- Only one agent audio element can play at a time (second line of defence against two voices).
- `room.startAudio()` added to unlock audio autoplay on Safari and iOS.
- Clearer status messages ("Getting ready", "Connecting", "Maya is joining") and specific errors
  for a blocked microphone or a failed connection. Failed attempts now release the mic and room.
- Transcript and booking card now use `textContent` instead of `innerHTML` (XSS fix).

### Agent (`agent.py`)
- `ctx.connect()` now runs before `session.start()`. Prompt, voice, model and tools are unchanged.

## Not changed on purpose
- `agent.py` prompt, voice, model and tools; `clinic_data.py`; n8n files.
- Session start options such as preemptive generation are already enabled by default in
  livekit-agents 1.5.1, and Gemini Live does its own voice detection, so no Silero VAD was added.

## Testing done
- Python and Node syntax checks pass; `token_server` imports.
- Both token endpoints return a unique room and a JWT whose `roomConfig` contains the
  `dental-receptionist` dispatch (decoded and verified with dummy keys).
- Not tested: a live audio call (needs real keys and a microphone).

## How to test locally
1. Restart the worker: `uv run agent.py dev` (or `.venv\Scripts\python.exe agent.py dev`).
2. Restart the token server: `.venv\Scripts\python.exe token_server.py`.
3. Open http://localhost:8080 and start a call. Hard-refresh first (Ctrl+F5).
4. Check that Maya greets once, in one voice. Try Start/End Call several times.
5. If you still hear two voices, make sure only one worker is running. The LiveKit Cloud worker
   (`CA_8F37HRZjfrdP`) and a local `agent.py dev` both register as `dental-receptionist` on the same
   project; LiveKit gives each job to one of them, but old and new code may behave differently.
   Stop the one you don't want to test.

## Deploy notes
- Vercel: pushing these changes updates the frontend and `/api/token`. This works with the old
  cloud agent.
- LiveKit Cloud worker: the `agent.py` change is small; redeploy when convenient using the
  temporary Python-only workspace workaround in [handoff-log](../03-operations/handoff-log.md).

## Rollback
Last known-good commit: `2b2760b` (see [handoff-log](../03-operations/handoff-log.md)). `git checkout` the changed files to revert.
