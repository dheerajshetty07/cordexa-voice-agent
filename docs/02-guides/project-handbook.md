# Cordexa Voice Agent Project Handbook

> **Docs moved (2026-12-18):** all project docs now live in docs/. See [docs/README.md](../README.md) for the index. File names changed: README.md is now setup-and-reference.md, HANDOFF.md is now handoff-log.md, PROJECT_HANDBOOK.md is now project-handbook.md.


## What This Project Is

This project is a voice-based AI receptionist demo for a dental clinic.

The AI receptionist is named **Maya**. A user opens a webpage, clicks **Start Call**, allows microphone access, and speaks naturally. Maya responds in real time, answers simple clinic questions, and can help with appointment booking.

This handbook is meant to help you understand the project in plain English:

-   what the project does
-   how the system works end to end
-   where each important part of the code lives
-   what is live right now
-   what is local-only
-   what you should be careful with when making future changes

## If You Only Remember 6 Things

1.  The project has **two main public pieces**:
    -   the website on **Vercel**
    -   the voice worker on **LiveKit Cloud**
2.  The AI receptionist logic lives mainly in `agent.py`.
3.  The browser interface lives in `frontend/index.html` and `frontend/style.css`.
4.  The public token endpoint for Vercel lives in `api/token.mjs`.
5.  The old local testing setup still exists and still works through `token_server.py`.
6.  There is richer mock clinic data in `clinic_data.py`, but the current live Maya is **not fully using it yet**.

## What Is Live Right Now

### Public demo

-   Public demo URL: `https://cordexa-voice-agent.vercel.app/`
-   Public hosting:
    -   **Vercel** serves the webpage and token endpoint
    -   **LiveKit Cloud** runs the voice worker

### Local demo

The local version is still available for testing and future edits:

-   `token_server.py` serves the website locally
-   `agent.py dev` runs the worker locally
-   this lets you keep iterating safely before changing the public demo

## The Big Picture

Think of the project as having **4 working layers**:

1.  **The webpage**
    -   this is what the user sees and clicks
2.  **The token layer**
    -   this securely prepares a LiveKit session
3.  **The voice worker**
    -   this is Maya herself
4.  **The model**
    -   this is Google Gemini, which powers Maya’s speech and reasoning

## End-to-End Flow

Here is the full flow in simple terms:

1.  A patient opens the webpage.
2.  The patient clicks **Start Call**.
3.  The site requests a secure token from `/api/token`.
4.  That token allows the browser to join a LiveKit room.
5.  Maya’s worker also joins that same room.
6.  The patient speaks through the browser microphone.
7.  Maya hears the audio, understands it, and responds with a natural voice.
8.  If the user wants to book an appointment, Maya collects the details.
9.  Maya confirms the booking.

In short:

-   **Vercel** gets the user into the session
-   **LiveKit** carries the live audio
-   **Maya** lives in the worker
-   **Gemini** powers the voice intelligence

## Visual Architecture

This diagram shows the full system shape at a glance, including the local development token path and the public Vercel token path.

![Cordexa voice agent architecture (v3, Dec 2026)](../assets/voice_agent_architecture_v3.png)

## Main Files And What They Do

### Core business logic

#### `agent.py`

This is the most important file in the project.

It defines:

-   Maya’s personality and prompt
-   the Gemini model being used
-   the selected voice
-   the appointment tools Maya can call
-   the worker entrypoint that joins the LiveKit room

If you want to understand “who Maya is,” start here.

#### `clinic_data.py`

This is a richer mock clinic knowledge file.

It contains:

-   clinic name
-   address
-   phone number
-   email
-   hours
-   service list
-   insurance information
-   new patient information
-   emergency care info
-   more advanced availability and booking logic

Important:

This file is **not fully wired into the live Maya flow right now**. It exists as a stronger data foundation for future improvements.

### Public web experience

#### `frontend/index.html`

This is the browser UI structure.

It contains:

-   the page layout
-   the logo area
-   the button the user clicks
-   the visualizer
-   the transcript area
-   the frontend call logic

It also contains the browser-side JavaScript for:

-   connecting to LiveKit
-   fetching the token
-   listening for Maya’s arrival
-   playing Maya’s voice
-   updating the screen state

#### `frontend/style.css`

This controls the visual design:

-   colors
-   typography
-   spacing
-   button styles
-   transcript styles
-   the visual look of the interface

### Local-only serving path

#### `token_server.py`

This is the original local server.

It does two jobs:

-   serves the frontend on `http://localhost:8080`
-   creates the LiveKit token at `/api/token`

This file is important for local testing, but it is **not** what Vercel runs publicly.

### Public Vercel serving path

#### `api/token.mjs`

This is the Vercel version of the token endpoint.

It does the production/public job of:

-   generating a LiveKit token
-   dispatching the worker
-   returning the room connection details to the browser

If you want to understand how the public demo starts a voice session, this is the key file.

#### `vercel.json`

This tells Vercel how to serve the project.

It currently rewrites:

-   `/` to the HTML file in `frontend/`
-   `/style.css` to the stylesheet in `frontend/`

This allows the repo to stay simple without moving the frontend into a separate framework.

### Deployment files

#### `livekit.toml`

This is the LiveKit Cloud deployment config.

It links the repo to:

-   the LiveKit subdomain
-   the deployed agent ID

#### `Dockerfile`

This is how LiveKit Cloud builds the worker container.

It packages the Python worker so the cloud environment can run Maya.

#### `.dockerignore`

This tells the container build process what files to exclude, such as:

-   local cache files
-   logs
-   env files
-   editor files

### Documentation

#### `docs/02-guides/setup-and-reference.md` (formerly `README.md`)

This is the main technical project document.

It includes:

-   setup
-   architecture
-   deployment notes
-   troubleshooting
-   progress history

#### `docs/03-operations/handoff-log.md` (formerly `HANDOFF.md`)

This is the project handoff log.

It is useful for understanding:

-   what was fixed
-   what changed over time
-   what is live now
-   what still matters for future work

#### `docs/01-overview/client-demo-overview.md` (formerly `CLIENT_DEMO_OVERVIEW.md`)

This is the non-technical client-facing summary.

It is intended for dental clinic stakeholders, not developers.

### Local state and support files

#### `appointments.json`

This is simple demo storage used by the current live `agent.py` booking flow.

It is not a real production database.

#### `.env.local`

This holds real local secrets for development.

Important:

-   do not commit it
-   do not share it publicly

#### `.env.example`

This is the safe template version of the environment variables.

#### `.gitignore`

This prevents sensitive or temporary files from being committed, including:

-   env files
-   logs
-   `appointments.json`
-   local virtual environments
-   `node_modules`

#### `pyproject.toml` and `uv.lock`

These define the Python dependencies.

#### `package.json` and `package-lock.json`

These define the Node dependency used for the Vercel token function.

## How Maya Herself Works

Maya is shaped by three main things:

### 1. Her prompt

This lives in `agent.py`.

The prompt tells Maya:

-   who she is
-   how she should sound
-   what questions she can answer
-   how she should book appointments

### 2. Her model

Also in `agent.py`.

The current model is:

-   `gemini-3.1-flash-live-preview`

### 3. Her voice

Also in `agent.py`.

The current voice is:

-   `Sulafat`

This is what makes her sound warmer and more natural.

## What The Project Can Do Today

Right now the project can:

-   load a polished browser interface
-   connect a user to a live audio session
-   let Maya greet the user
-   answer simple clinic questions
-   help with basic appointment booking
-   confirm appointments
-   run locally for testing
-   run publicly through Vercel + LiveKit Cloud

## What The Project Does Not Fully Do Yet

This is still a demo/prototype, so there are limits.

It does not yet include:

-   a real clinic scheduling system
-   durable production database storage
-   full CRM integration
-   advanced staff-side admin tools
-   rich patient authentication
-   complete user-facing error messaging for every edge case

## The Two Modes You Should Understand

### Mode 1: Local development mode

This is for safe testing and iteration.

How it works:

-   browser runs locally
-   `token_server.py` runs locally
-   `agent.py dev` runs locally

Why it matters:

-   best place to test changes first
-   safest place to debug
-   lets you experiment without touching the public demo immediately

### Mode 2: Public demo mode

This is for sharing the demo.

How it works:

-   Vercel serves the webpage
-   Vercel runs `/api/token`
-   LiveKit Cloud runs the actual worker

Why it matters:

-   this is what outside viewers and clients use
-   it is better for demos and sharing

## Core Competencies Of The Codebase

If you think about the project in terms of “what it is good at,” the core competencies are:

### 1. Real-time voice interaction

The codebase is built to let a user speak naturally and receive a spoken answer in return.

### 2. Receptionist-style conversational flow

Maya is not just a generic chatbot. The prompt and workflow are aimed at a front-desk experience.

### 3. Secure session setup

The token flow is there to connect the browser to LiveKit safely.

### 4. Flexible deployment

The project now supports:

-   local development
-   public Vercel hosting
-   LiveKit Cloud worker hosting

### 5. Expandable clinic knowledge

There is already a richer mock clinic data file available for future upgrades.

## Where To Look If You Want To Change Something

### Change Maya’s tone or personality

Look in:

-   `agent.py`

### Change Maya’s voice

Look in:

-   `agent.py`

### Change the UI

Look in:

-   `frontend/index.html`
-   `frontend/style.css`

### Change the public token behavior

Look in:

-   `api/token.mjs`

### Change the local token behavior

Look in:

-   `token_server.py`

### Improve clinic facts and FAQs

Look in:

-   `clinic_data.py`
-   `agent.py`

### Change cloud deployment settings

Look in:

-   `livekit.toml`
-   `Dockerfile`
-   `vercel.json`

## Important Things To Be Careful With

### 1. Do not mix up local and public paths

There are now two token flows:

-   local: `token_server.py`
-   public: `api/token.mjs`

This is normal, but easy to forget.

### 2. Do not expose secrets

Keep these private:

-   `.env.local`
-   any real API keys
-   any real project secrets

### 3. Do not assume `clinic_data.py` is fully live

It contains stronger mock data, but the current live Maya still mainly follows the simpler prompt in `agent.py`.

### 4. Do not treat `appointments.json` as production storage

It is useful for a demo, but not a real booking backend.

## Recommended Mental Model

If you want a simple way to remember the project, think of it like this:

-   **frontend** = what the patient sees
-   **token endpoint** = what starts the secure session
-   **LiveKit** = what carries the live audio
-   **agent.py** = Maya’s brain and receptionist behavior
-   **Gemini** = the voice intelligence behind Maya
-   **clinic_data.py** = the richer knowledge base for future growth

## Suggested Safe Workflow For Future Changes

If you want to make future changes without getting lost, the safest order is:

1.  Understand whether the change is:
    -   UI
    -   prompt
    -   token/deployment
    -   clinic knowledge
2.  Make the change locally first
3.  Test using the local setup
4.  Only then test on the public deployment
5.  Update the docs after any meaningful change

## Final Takeaway

This project is no longer just a local prototype.

It now has:

-   a working local development path
-   a working public demo path
-   a cloud-hosted voice worker
-   a clear place for UI changes
-   a clear place for Maya’s prompt and behavior
-   a richer clinic-data foundation for future upgrades

The best way to understand it is:

Maya is a voice receptionist running in the cloud, the browser is the front door, and this repo contains both the public demo path and the local development path.
