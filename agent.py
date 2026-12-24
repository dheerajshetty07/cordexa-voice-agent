"""
Cordexa Dental AI voice receptionist worker.

This worker targets the installed LiveKit stack in this repo:
  - livekit-agents==1.5.1
  - livekit-plugins-google==1.5.1

The previous version mixed an older `multimodal` example with the newer
AgentSession API, which prevented the worker from importing at all.
"""

from __future__ import annotations

import json
import asyncio
import logging
import os
import re
import sys
import time as clock
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    WorkerOptions,
    cli,
    get_job_context,
    llm,
    room_io,
)
from livekit.plugins import google

load_dotenv(dotenv_path=Path(__file__).with_name(".env.local"))

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
logger = logging.getLogger("dental-receptionist")

APPOINTMENTS_FILE = Path(__file__).with_name("appointments.json")
# Models can be swapped without code changes (set in .env.local or LiveKit secrets).
# FALLBACK_MODEL is optional: if the primary model fails to start, retry with it.
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-3.1-flash-live-preview").strip()
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "").strip()

# Cost cap: every call ends after this many seconds (Maya wraps up 30s earlier).
MAX_CALL_SECONDS = int(os.getenv("MAX_CALL_SECONDS", "600"))
MAX_FIELD_LENGTH = 80
VOICE_NAME = "Sulafat"
CLINIC_TIMEZONE = "America/Chicago"

PRODUCTION_AGENT_NAME = "dental-receptionist"
LOCAL_AGENT_NAME = "dental-receptionist-local"


def resolve_agent_name(argv: list[str]) -> str:
    """Name this worker registers under. `agent.py dev` gets its own name, so a
    local worker never answers callers from the public site (and vice versa)."""
    configured = os.getenv("AGENT_NAME", "").strip()
    if configured:
        return configured
    return LOCAL_AGENT_NAME if "dev" in argv[1:] else PRODUCTION_AGENT_NAME


INSTRUCTIONS = (
    "You are Maya, a warm and professional receptionist for Cordexa Dental Clinic. "
    "Speak with a pleasant, polished, slightly friendly front-desk style. "
    "Use natural rhythm, gentle warmth, and calm confidence. "
    "Sound conversational and human, not robotic, monotone, overly formal, or overly chirpy. "
    "You are multilingual and should automatically respond in the same language the caller uses whenever possible. "
    "If the caller switches languages, follow them naturally and continue in the new language without making a big deal about it. "
    "If the caller uses a mix of languages, respond in the clearest helpful way, usually matching their most recent language. If the caller speaks Hindi, reply in Hindi. "
    "Do not say that you only speak English unless a system limitation truly prevents you from understanding the caller. "
    "Translate clinic facts faithfully into the caller's language without changing their meaning. "
    "You can answer basic clinic questions using these clinic facts. "
    "The clinic is located at 742 Evergreen Terrace, Suite 200, Springfield, IL 62704. "
    "The phone number is (555) 234-5678 and the email is hello@cordexadental.com. "
    "Office hours are Monday through Friday from 8 AM to 6 PM, Saturday from 9 AM to 2 PM, and Sunday closed. "
    "Services include general checkups and cleanings, teeth whitening, fillings and crowns, root canals, orthodontics and Invisalign, pediatric dentistry, emergency dental care, and dental implants. "
    "We accept most major dental insurance plans including Delta Dental, Cigna, Aetna, MetLife, and Guardian, and we offer a 15 percent self-pay discount for patients without insurance. "
    "New patients should arrive 15 minutes early with a photo ID and insurance card, and a new patient exam and cleaning typically takes about 60 minutes. "
    "For dental emergencies, tell callers that same-day emergency appointments may be available and direct them to call the clinic immediately. "
    "If someone asks about appointment openings, use the check_availability tool. "
    "When someone wants to book, collect their full name and preferred appointment time, "
    "then call the book_appointment tool. Work out the exact calendar date from today's date before calling a tool. "
    "Only say a visit is booked when the tool says it is confirmed. If the tool says a time is taken or closed, tell the caller and offer the openings it gives you. "
    "After the tool succeeds, confirm the name, weekday, date and time clearly in one short sentence. "
    "Callers may also type a message instead of speaking; answer it out loud in the same way. "
    "If the caller's first message is already a question, say a two-word hello and answer it straight away. "
    "Do not invent services, prices, hours, or policies beyond the facts above. "
    "Keep each response concise and easy to follow on a phone call."
)


def clinic_now() -> datetime:
    """Wall-clock time at the clinic (falls back to machine time without tz data)."""
    try:
        return datetime.now(ZoneInfo(CLINIC_TIMEZONE)).replace(tzinfo=None)
    except ZoneInfoNotFoundError:
        return datetime.now()


def _say_day(moment: datetime) -> str:
    return f"{moment:%A, %B} {moment.day}"


def build_instructions(now: datetime) -> str:
    """Add today's date, so "tomorrow" and "next Tuesday" mean something to Maya."""
    return f"{INSTRUCTIONS} Today is {_say_day(now)}, {now.year}."


def _say_slot(slot: datetime) -> str:
    minutes = f":{slot.minute:02d}" if slot.minute else ""
    return f"{_say_day(slot)} at {slot.hour % 12 or 12}{minutes} {slot:%p}"


WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# (opening hour, closing hour, start times to suggest); no entry means closed
WEEKDAY_SCHEDULE = (8, 18, (9, 11, 14, 16))
SCHEDULE = {day: WEEKDAY_SCHEDULE for day in range(5)} | {5: (9, 14, (10, 12))}
VISIT_LENGTH = timedelta(minutes=60)


def _is_taken(slot: datetime, taken: list[datetime]) -> bool:
    return any(abs(slot - other) < VISIT_LENGTH for other in taken)


def _free_slots(day: datetime, now: datetime, taken: list[datetime]) -> list[datetime]:
    if day.weekday() not in SCHEDULE:
        return []
    starts = (day.replace(hour=h, minute=0, second=0, microsecond=0) for h in SCHEDULE[day.weekday()][2])
    return [slot for slot in starts if slot > now and not _is_taken(slot, taken)]


def _list_slots(slots: list[datetime]) -> str:
    return "; ".join(_say_slot(slot) for slot in slots[:3])


def _next_openings(now: datetime, taken: list[datetime]) -> list[datetime]:
    """The first free slot on each upcoming day, so the caller hears a real choice."""
    days = (_free_slots(now + timedelta(days=offset), now, taken) for offset in range(15))
    return [slots[0] for slots in days if slots]


def describe_openings(requested: str, now: datetime, taken: list[datetime] | None = None) -> str:
    """Free example slots for a day, a date (YYYY-MM-DD) or "any time"."""
    taken = taken or []
    query = requested.lower()

    day = None
    if exact := re.search(r"\d{4}-\d{2}-\d{2}", query):
        try:
            day = datetime.fromisoformat(exact[0])
        except ValueError:
            return "That is not a valid date. Ask the caller for the date again."
    elif "today" in query:
        day = now
    elif "tomorrow" in query:
        day = now + timedelta(days=1)
    else:
        weekday = next((i for i, name in enumerate(WEEKDAYS) if name in query), None)
        if weekday is not None:
            day = now + timedelta(days=(weekday - now.weekday()) % 7)
            if day.weekday() in SCHEDULE and not _free_slots(day, now, taken):
                day += timedelta(days=7)  # that day is over or full: try next week

    if day is None:
        return f"Openings: {_list_slots(_next_openings(now, taken))}. Ask which one the caller would like."
    if day.weekday() not in SCHEDULE:
        return (
            "The clinic is closed on Sundays. "
            f"The nearest openings are {_list_slots(_next_openings(now, taken))}."
        )

    slots = _free_slots(day, now, taken)
    if "morning" in query:
        slots = [slot for slot in slots if slot.hour < 12]
    elif "afternoon" in query:
        slots = [slot for slot in slots if slot.hour >= 12]
    if slots:
        return f"Openings: {_list_slots(slots)}. Ask which one the caller would like."
    return (
        f"There are no openings left for {requested}. "
        f"The nearest openings are {_list_slots(_next_openings(now, taken))}."
    )


def _why_not_bookable(slot: datetime, now: datetime) -> str | None:
    if slot.weekday() not in SCHEDULE:
        return "The clinic is closed on Sundays."
    opens, closes, _ = SCHEDULE[slot.weekday()]
    midnight = slot.replace(hour=0, minute=0)
    if slot < midnight + timedelta(hours=opens) or slot + VISIT_LENGTH > midnight + timedelta(hours=closes):
        return "That time is outside office hours (a visit takes an hour and must end before closing)."
    if slot <= now:
        return "That time has already passed."
    return None


@asynccontextmanager
async def _bookings_lock():
    """One booking at a time. Each call runs in its own process, so a lock file
    is needed to stop two callers taking the same slot at the same moment."""
    lock = APPOINTMENTS_FILE.with_suffix(".lock")
    deadline = clock.monotonic() + 5
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):  # Windows reports a closing file as the latter
            try:
                if clock.time() - lock.stat().st_mtime > 10:  # left behind by a crash
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if clock.monotonic() > deadline:
                raise TimeoutError("Bookings are locked") from None
            await asyncio.sleep(0.02)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def _taken_slots(appointments: list[dict[str, str]]) -> list[datetime]:
    """Booked start times. Older demo bookings have no exact date, so hold no slot."""
    return [datetime.fromisoformat(a["start"]) for a in appointments if a.get("start")]


def _load_appointments() -> list[dict[str, str]]:
    if not APPOINTMENTS_FILE.exists():
        return []

    try:
        with APPOINTMENTS_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, list):
            return data
    except (OSError, ValueError):  # ValueError covers bad JSON and bad encoding
        pass
    logger.warning("%s is unreadable; starting from an empty list", APPOINTMENTS_FILE.name)
    return []


def _save_appointments(appointments: list[dict[str, str]]) -> None:
    if not _load_appointments() and APPOINTMENTS_FILE.exists() and APPOINTMENTS_FILE.read_bytes().strip() not in (b"", b"[]"):
        # Unreadable, not empty: keep a copy instead of overwriting it.
        backup = APPOINTMENTS_FILE.with_name(f"appointments.corrupt-{uuid.uuid4().hex[:6]}.json")
        APPOINTMENTS_FILE.replace(backup)
        logger.warning("Kept the unreadable bookings file as %s", backup.name)

    # Write to a temp file first, so a crash mid-write cannot damage the bookings.
    temp = APPOINTMENTS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(appointments, indent=2), encoding="utf-8")
    temp.replace(APPOINTMENTS_FILE)


async def _publish_booking_event(booking_id: str, name: str, time: str) -> None:
    """Send a booking_confirmation data message to the caller's browser.

    Best effort: a failure here must never break the booking itself.
    """
    try:
        room = get_job_context().room
        payload = json.dumps(
            {
                "type": "booking_confirmation",
                "booking_id": booking_id,
                "patient_name": name,
                "appointment_time": time,
            }
        ).encode("utf-8")
        await room.local_participant.publish_data(
            payload, reliable=True, topic="booking"
        )
    except Exception:
        logger.warning("Could not publish booking confirmation", exc_info=True)


class DentalReceptionist(Agent):
    def __init__(self, model_name: str = MODEL_NAME) -> None:
        super().__init__(
            instructions=build_instructions(clinic_now()),
            llm=google.realtime.RealtimeModel(
                model=model_name,
                voice=VOICE_NAME,
            ),
        )
        self._booked_in_call: set[str] = set()  # booking references

    @llm.function_tool(
        description=(
            "Book a dental visit, or move the visit this caller already booked in this call "
            "(same name, new time). Refuses times that are taken or closed."
        )
    )
    async def book_appointment(self, patient_name: str, date: str, time: str) -> str:
        """Save a demo appointment if the slot is free.

        Args:
            patient_name: Full name of the patient.
            date: Calendar date of the visit as YYYY-MM-DD.
            time: Start time in 24-hour HH:MM, such as 14:00.
        """

        name = patient_name.strip()[:MAX_FIELD_LENGTH]
        if not name or not date.strip() or not time.strip():
            return "I still need the patient's name and the preferred day and time."
        try:
            slot = datetime.strptime(f"{date.strip()} {time.strip()}", "%Y-%m-%d %H:%M")
        except ValueError:
            return "Not booked. Give a valid date as YYYY-MM-DD and time as HH:MM."

        now = clinic_now()
        try:
            async with _bookings_lock():
                appointments = _load_appointments()
                start = slot.isoformat(timespec="minutes")
                mine = [a for a in appointments if a.get("name", "").lower() == name.lower()]
                booking = next((a for a in mine if a.get("start") == start), None)

                if booking is None:  # otherwise it is a repeat of the same request
                    # Changing the time during a call moves the visit, freeing the old slot.
                    moved = next((a for a in mine if a.get("id") in self._booked_in_call), None)
                    others = [a for a in appointments if a is not moved]
                    taken = _taken_slots(others)
                    problem = _why_not_bookable(slot, now)
                    if problem is None and _is_taken(slot, taken):
                        problem = "That time is already taken."
                    if problem:
                        return f"Not booked. {problem} {describe_openings(date.strip(), now, taken)}"

                    booking_id = moved["id"] if moved else f"CDX-{uuid.uuid4().hex[:6].upper()}"
                    booking = {"id": booking_id, "name": name, "time": _say_slot(slot), "start": start}
                    _save_appointments([*others, booking])
        except OSError:  # includes TimeoutError
            logger.exception("Could not save the booking")
            return "Not booked. The booking system is busy. Apologise and offer to try again."

        self._booked_in_call.add(booking["id"])
        logger.info("Booked appointment %s", booking["id"])  # no patient details in logs

        # Tell the browser so it can fill in the appointment card.
        await _publish_booking_event(booking["id"], booking["name"], booking["time"])

        return (
            f"Appointment confirmed for {booking['name']}: {booking['time']}. "
            f"The reference is {booking['id']} (it is on the caller's screen, only read it out if asked)."
        )

    @llm.function_tool(description="Check which appointment times are free.")
    async def check_availability(self, date_or_time: str) -> str:
        """Return a few example openings for the caller.

        Args:
            date_or_time: The day the caller prefers, in English, with morning or afternoon if they
                said so ("Tuesday afternoon"), or a date as YYYY-MM-DD if it is over a week away.
        """

        try:
            async with _bookings_lock():
                taken = _taken_slots(_load_appointments())
        except OSError:
            logger.exception("Could not read the bookings")
            return "The booking system is busy. Apologise and offer to try again."
        return describe_openings(date_or_time.strip(), clinic_now(), taken)


# Set by the token endpoint when the visitor tapped a question to start the call.
QUESTION_FIRST_ATTRIBUTE = "call.question_first"
QUESTION_WAIT_SECONDS = 5


def _greet(session: AgentSession) -> None:
    session.generate_reply(
        instructions=(
            "The caller just joined. Introduce yourself as Maya from Cordexa Dental "
            "and ask how you can help in a single friendly sentence."
        )
    )


async def _open_conversation(
    session: AgentSession, attributes: dict[str, str], got_message: asyncio.Event
) -> None:
    """Greet the caller, unless their question is already on its way: then the
    answer comes first, and the greeting is only a fallback if nothing arrives."""
    if attributes.get(QUESTION_FIRST_ATTRIBUTE) == "true":
        try:
            await asyncio.wait_for(got_message.wait(), QUESTION_WAIT_SECONDS)
            return
        except asyncio.TimeoutError:
            logger.warning("No opening question arrived; greeting instead")
    _greet(session)


_background_tasks: set[asyncio.Task] = set()


async def _enforce_call_limit(ctx: JobContext, session: AgentSession) -> None:
    """End the call after MAX_CALL_SECONDS so a forgotten tab cannot run up cost."""
    wrap_up_at = max(MAX_CALL_SECONDS - 30, 1)
    await asyncio.sleep(wrap_up_at)
    try:
        session.generate_reply(
            instructions=(
                "The call has reached its time limit. Politely thank the caller, tell them "
                "the call must end now and they can call back anytime, then say goodbye."
            )
        )
    except Exception:
        logger.warning("Could not send wrap-up message", exc_info=True)
    await asyncio.sleep(MAX_CALL_SECONDS - wrap_up_at)
    logger.info("Call time limit reached; closing room %s", ctx.room.name)
    # Leaving is not enough: the caller would sit in a silent room with a live mic.
    await ctx.delete_room()
    ctx.shutdown(reason="max call duration reached")


async def entrypoint(ctx: JobContext) -> None:
    logger.info("Job started: %s", ctx.job.id)

    # Join the room first, so the caller already in the room is detected at once
    # (the caller is present before the agent is dispatched via the token).
    await ctx.connect()

    got_message = asyncio.Event()

    async def on_text(active: AgentSession, event: room_io.TextInputEvent) -> None:
        got_message.set()
        await active.interrupt()
        active.generate_reply(user_input=event.text)

    options = room_io.RoomOptions(text_input=room_io.TextInputOptions(text_input_cb=on_text))

    session = AgentSession()
    try:
        await session.start(agent=DentalReceptionist(), room=ctx.room, room_options=options)
    except Exception:
        if not FALLBACK_MODEL or FALLBACK_MODEL == MODEL_NAME:
            raise
        logger.exception("Primary model %s failed; retrying with %s", MODEL_NAME, FALLBACK_MODEL)
        session = AgentSession()
        await session.start(agent=DentalReceptionist(FALLBACK_MODEL), room=ctx.room, room_options=options)

    participant = await ctx.wait_for_participant()
    logger.info("Patient joined the room: %s", participant.identity)

    logger.info("Maya session is live in room '%s'", ctx.room.name)

    # Start the cost cap before anything that waits.
    task = asyncio.create_task(_enforce_call_limit(ctx, session))
    _background_tasks.add(task)  # keep a reference so it is not garbage collected
    task.add_done_callback(_background_tasks.discard)

    await _open_conversation(session, participant.attributes, got_message)


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=resolve_agent_name(sys.argv),
        )
    )
