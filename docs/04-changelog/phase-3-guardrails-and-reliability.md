# Phase 3: Guardrails, Recovery and Tests

Date: 2026-12-18
Scope note: n8n was dropped (server no longer available). CRM / Google Sheets integration is **ideas only**, see
[CRM integration ideas](../05-roadmap/crm-integration-ideas.md).

## What changed

| Area | Change | Where |
|---|---|---|
| Cost cap | Every call ends after `MAX_CALL_SECONDS` (default 600 = 10 min). Maya says a polite wrap-up 30 s before. | `agent.py` |
| Token lifetime | Tokens expire after 10 min (`TOKEN_TTL_SECONDS`) | both token endpoints |
| Room hygiene | Empty rooms close after 15 s, max 3 participants per room | both token endpoints |
| Rate limiting | Per-IP sliding window: Vercel 10 requests/min, local 30/min. Returns HTTP 429 | `lib/guards.mjs`, `token_server.py` |
| CORS lock-down | Removed `Access-Control-Allow-Origin: *`. Same-origin only; extra origins via `ALLOWED_ORIGINS`. Other origins get 403 | both token endpoints |
| Error hiding | Token errors no longer return internal error text to the browser (still logged) | `api/token.mjs` |
| Input limits | Booking name and time capped at 80 characters | `agent.py` |
| Reconnect and error states | UI shows "reconnecting", "reconnected", "Maya disconnected", "Maya is taking too long" (20 s), "ended by server (time limit or lost connection)", rate-limit and mic-blocked messages | `frontend/index.html` |
| Model fallback | `MODEL_NAME` and optional `FALLBACK_MODEL` env vars; if the primary model fails to start, the worker retries with the fallback | `agent.py` |
| Tests | 4 Node tests (token, rate limit, CORS, methods) and 4 Python tests (rate limit, origin, booking tool, corrupt file) | `tests/` |

New file: `lib/guards.mjs` holds the shared limiter and origin check (kept outside `api/` so Vercel only
treats `api/token.mjs` as an endpoint).

## Verified
- `npm test` passes (4/4). `python -m unittest discover -s tests` passes (4/4).
- Live local check: token returns 200 and has no wildcard CORS header, a foreign `Origin` gets 403,
  40 rapid requests gave 29 x 200 then 11 x 429 (30/min limit).
- Dev worker auto-reloaded and registered without errors; frontend script passes a syntax check.

## Not verified live (needs a real call)
- The 10-minute cutoff and wrap-up message (test quickly with `MAX_CALL_SECONDS=60` in `.env.local`).
- Reconnect messages (toggle Wi-Fi during a call).
- `FALLBACK_MODEL` has no default, because I could not verify a stable replacement model name. Set it once you pick one.

## Known limits
- The Vercel rate limiter is in memory per serverless instance, so it slows abuse but is not a hard global cap
  (see [deployment and guardrails](../02-guides/deployment-and-guardrails.md)).
- Anyone can still start a call (no login). The time cap, rate limit and token expiry bound the cost.

## Deploy
- Vercel: push to deploy. Optionally set `ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MINUTE` in project env vars.
- LiveKit Cloud worker: redeploy to get the call cap, booking event and model settings. The Dockerfile now uses Python 3.12.

## Follow-up: code structure cleanup
Moved without changing behaviour: browser script split out of `index.html` into `frontend/app.js`; library moved to
`frontend/vendor/`; `n8n/` to `archive/n8n/`; `clinic_data.py` to `reference/`; `vercel.json` rewrites updated;
`.dockerignore` now keeps non-worker folders out of the worker image. `agent.py` and `token_server.py` were not moved
(deploy entry points). Verified: all four local URLs return 200, no new browser console errors, tests pass.
Remember to redeploy to Vercel so the new file paths and rewrites go live together.