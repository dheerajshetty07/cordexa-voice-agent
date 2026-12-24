# Phase 4: Demo Experience and Reliability (December 2026)

## Page
- New design built around the clinic appointment card, which Maya fills in when a visit is booked.
- Built-in guidance: tappable questions (before and during a call), live status with hints, a three-step
  guide, and the facts Maya knows so visitors can check her answers.
- Visitors are invited to switch language mid-call: Spanish and French questions, the guide, and a one-time hint.
- Works without a microphone: tap or type, and Maya answers out loud.
- Tapping a question to start a call skips the greeting and does not wait for the microphone prompt: the answer
  starts about 2 seconds after the tap (was about 7). Mid-call taps show "Maya is thinking" at once.
- Mute, call timer, cancel while connecting, and specific error messages with a fix.

## Bugs fixed
| Bug | Fix |
|---|---|
| At the time limit Maya left, but the caller stayed connected with a live microphone | Worker deletes the room; page also ends the call when Maya leaves |
| Microphone stayed on if the token request failed | One exit path always releases it |
| Previous transcript and booking stayed on screen in the next call | Cleared when a call starts |
| Failure messages were overwritten by "Call ended by the server" | Late events from a finished call are ignored |
| Maya offered Sunday openings and did not know today's date | Openings follow office hours; date added to her instructions |
| Maya double-booked slots and saved days without dates | Bookings use an exact date and time; taken, closed and past times are refused and free ones offered |
| A damaged `appointments.json` was overwritten, losing bookings | Kept as a backup; writes are atomic |
| Patient names were written to worker logs | Only the booking reference is logged |
| Local token server crashed instead of reporting missing keys | JSON error response |
| One idle browser connection froze the local token server | Threaded server |
| Local token server was open to the whole network and sent internal errors to the browser | Listens on 127.0.0.1; generic error |
| A local worker shared the public site's agent name and could take its callers | `agent.py dev` uses `dental-receptionist-local` |

## Going live
Vercel picks up the page. The time limit, dates, opening hours and booking storage fixes need a LiveKit Cloud worker redeploy.
Deploy the worker first: it works with the old page, while the new page relies on it to skip the greeting.
