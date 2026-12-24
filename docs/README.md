# Cordexa Voice Agent: Documentation Index

Everything about the project lives in this folder. Start with the section that matches what you need.

| Section | Read this if you want to... | Document |
|---|---|---|
| **1. Overview** | Explain the demo to a clinic or non-technical person | [Client demo overview](01-overview/client-demo-overview.md) |
| **2. Guides** | Install, run and troubleshoot the project | [Setup and reference](02-guides/setup-and-reference.md) |
| **2. Guides** | Deploy, configure limits, and run tests | [Deployment and guardrails](02-guides/deployment-and-guardrails.md) |
| **2. Guides** | Understand how the code is organised and what each file does | [Project handbook](02-guides/project-handbook.md) |
| **3. Operations** | See deploy history, baselines and recovery points | [Handoff log](03-operations/handoff-log.md) |
| **4. Changelog** | See what changed in each improvement phase | [Phase 1: connection speed](04-changelog/phase-1-connection-speed.md), [Phase 2: fixes](04-changelog/phase-2-fixes.md), [Phase 3: guardrails](04-changelog/phase-3-guardrails-and-reliability.md), [Phase 4: demo experience](04-changelog/phase-4-demo-experience.md) |
| **5. Roadmap** | Decide what to build next | [CRM / Google Sheets ideas](05-roadmap/crm-integration-ideas.md) |

## Quick facts
- **Public demo:** https://cordexa-voice-agent.vercel.app/
- **Stack:** LiveKit Agents 1.5.1, Gemini Live, Vercel (frontend + token), LiveKit Cloud (worker)
- **Run locally:** `.venv\Scripts\python.exe token_server.py` and `.venv\Scripts\python.exe agent.py dev`, then open http://localhost:8080
- **n8n:** retired (server no longer available). The `archive/n8n/` folder is kept locally only (not published to GitHub).

## Code map (start here as a developer)
![Code map](assets/codebase_architecture.png)

**Reading it:** the three coloured boxes are the only running programs. (A) the website asks the token service for a token. (B) it joins a LiveKit room with that token. (C) LiveKit sends Maya into the room, and she talks to Gemini and saves bookings. Edit the SVG at docs/assets/codebase_architecture.svg and re-export the PNG when the code changes.

## Project structure
```
cordexa-voice-agent/
├── agent.py              Maya (LiveKit worker). Must stay at the root for deploys
├── token_server.py       Local server: static site + /api/token (local testing)
├── api/token.mjs         Vercel: /api/token endpoint
├── lib/guards.mjs        Shared rate limit + origin check for the Vercel endpoint
├── frontend/             Website
│   ├── index.html        Page markup
│   ├── app.js            Browser logic (connect, transcript, visualizer)
│   ├── style.css         Styles
│   └── vendor/           Pinned livekit-client library
├── tests/                Node + Python tests
├── reference/            clinic_data.py: sample data for the future CRM work (not used by Maya)
├── archive/n8n/          Retired n8n workflow files (local only, not on GitHub)
├── docs/                 All documentation (this folder)
├── Dockerfile, livekit.toml, pyproject.toml, uv.lock    Worker build + deploy
└── package.json, vercel.json                            Vercel build
```
Files that must stay at the root: `agent.py` (LiveKit deploy), `api/` and `vercel.json` (Vercel), `Dockerfile`, `livekit.toml`.

> Older docs (handbook, handoff log, earlier changelogs) refer to files by their original locations
> (for example `frontend/index.html` for all browser code, `n8n/`, `clinic_data.py`). Use the tree above
> for current locations.
![Architecture](assets/voice_agent_architecture_v3.png)
