# Ideas: Connecting Maya to a Lightweight CRM or Google Sheets

Status: ideas only, nothing built. This replaces the retired n8n plan.

## What Maya needs from any backend
Four actions: **check availability**, **book**, **look up** an existing booking, **cancel/reschedule**.
Today `book_appointment` writes a local `appointments.json` (lost on cloud restarts) and
`check_availability` returns made-up slots.

## Security rules that apply to every option
1. **The agent worker is the only thing that talks to the backend.** The browser never gets a CRM or Sheets credential.
2. Keep credentials in LiveKit Cloud secrets / Vercel env vars, never in the repo. Use a least-privilege
   key (one sheet or one table, not the whole account).
3. **Validate tool input** (name, phone, time format) before sending; cap lengths.
4. Treat caller speech as untrusted: never let the model pick the record, table or URL.
5. Put a timeout (3-5 s) and a spoken fallback on every call ("Let me note that and have the team confirm").
6. Log booking IDs, not full personal details. Collect the minimum: name, phone, time. (If this ever handles real
   patients, health-related data brings HIPAA duties. Use a HIPAA-eligible vendor with a BAA.)
7. Make bookings **idempotent** (booking ID, check for duplicates) so a retry never double-books.

## Options, best first for a demo or small clinic

### A. Airtable or Supabase (my top pick)
Real tables, a simple REST API, row-level permissions, and a free tier. Maya calls one small REST helper from the worker.
- Pros: real availability queries, unique constraints against double-booking, a friendly web UI for staff, easy to move to Postgres later.
- Cons: one more account to manage.
- Security: scoped API key stored as a worker secret; Supabase row-level security if using it.

### B. Google Sheets via a service account (fastest, closest to "just a sheet")
Python `gspread`, or the Sheets API, with a **service account** that has access to exactly one spreadsheet.
- Pros: free, clinic staff already know Sheets, 1-2 hours of work.
- Cons: weak concurrency (two simultaneous bookings can collide), slow-ish calls (about 0.5-1.5 s), no real constraints.
- Security: share the sheet only with the service account email; never use a personal OAuth token; keep the JSON key as a secret.
- Tip: use one `Slots` tab (pre-generated open slots) and one `Bookings` tab, and "claim" a slot by updating its row.

### C. A tiny HTTPS endpoint you own (adapter pattern, most flexible)
A small function on Vercel (you already have `api/`) such as `/api/booking` that wraps whatever backend you choose.
The worker calls it with a shared secret header. Swapping Sheets for a CRM later means changing only that function.
- Pros: one place for validation, rate limits and logging; backend can change without touching Maya.
- Cons: one extra hop (about 100 ms) and one more thing to secure (use a long secret and HMAC-signed requests).

### D. Real clinic CRM / scheduler with an API
HubSpot (free CRM), Zoho, Pipedrive, or a booking tool such as Cal.com (self-hostable, has an availability and booking API).
- Cal.com is a strong fit if you want true calendar availability plus confirmation emails and reminders for free.
- HubSpot or Zoho: best for storing the caller as a contact and logging the call, weaker for slot scheduling.
- Security: OAuth app or private-app token, scoped to contacts and meetings only.

### E. Workflow tools (n8n replacement)
Make.com, Zapier or Pipedream webhooks can do the same job without a server of your own. Easy, but add per-run
cost and another vendor in the data path. Good for prototypes, not for a latency-sensitive voice call.

## Suggested path
1. **Now:** build option C's adapter in front of **Sheets (B)** for a fast, free demo with real persistence.
2. **When it matters:** swap the adapter's backend to **Supabase/Airtable or Cal.com** with no change to Maya.
3. Also push each completed booking to the clinic by email or SMS so a human always sees it.

## Making it seamless in a voice call
- Check availability **while Maya speaks a short filler** ("one moment") so the pause feels natural.
- Cache the next few days of slots at session start so most availability questions answer instantly.
- Confirm back what was booked and read the booking ID digit by digit.
- On any backend failure, Maya should take the details and say the team will confirm, never fail silently.
- Send a booking event to the page (already added in Phase 2) so the UI card reflects the real record.

## Decision for you
Pick A, B or D for the data store. C is recommended with whichever you choose.
