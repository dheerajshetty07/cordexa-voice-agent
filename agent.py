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
import uuid
from pathlib import Path

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    WorkerOptions,
    cli,
    get_job_context,
    llm,
)
from livekit.plugins import google

load_dotenv(dotenv_path=".env.local")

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
    "then call the book_appointment tool. After the tool succeeds, confirm the booking "
    "clearly in one short sentence. "
    "Do not invent services, prices, hours, or policies beyond the facts above. "
    "Keep each response concise and easy to follow on a phone call."
)


def _load_appointments() -> list[dict[str, str]]:
    if not APPOINTMENTS_FILE.exists():
        return []

    try:
        with APPOINTMENTS_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return []

    return data if isinstance(data, list) else []


def _save_appointments(appointments: list[dict[str, str]]) -> None:
    with APPOINTMENTS_FILE.open("w", encoding="utf-8") as handle:
        json.dump(appointments, handle, indent=2)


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
            instructions=INSTRUCTIONS,
            llm=google.realtime.RealtimeModel(
                model=model_name,
                voice=VOICE_NAME,
            ),
        )

    @llm.function_tool(description="Book a dental appointment for a patient by name and time.")
    async def book_appointment(self, patient_name: str, appointment_time: str) -> str:
        """Save a mock appointment and return a spoken confirmation.

        Args:
            patient_name: Full name of the patient.
            appointment_time: Preferred appointment time such as "Tuesday at 2 PM".
        """

        clean_name = patient_name.strip()[:MAX_FIELD_LENGTH]
        clean_time = appointment_time.strip()[:MAX_FIELD_LENGTH]

        if not clean_name or not clean_time:
            return "I still need both the patient's name and the preferred appointment time."

        appointments = _load_appointments()
        appointments.append({"name": clean_name, "time": clean_time})
        _save_appointments(appointments)

        logger.info("Booked appointment for %s at %s", clean_name, clean_time)

        # Tell the browser so it can show the "Appointment Booked" card.
        booking_id = f"CDX-{uuid.uuid4().hex[:6].upper()}"
        await _publish_booking_event(booking_id, clean_name, clean_time)

        return (
            f"Appointment confirmed for {clean_name} at {clean_time}. "
            "We look forward to seeing you."
        )

    @llm.function_tool(description="Check general appointment availability for a requested time.")
    async def check_availability(self, date_or_time: str) -> str:
        """Return a few simple example openings for the caller.

        Args:
            date_or_time: The time window or day the caller prefers.
        """

        requested = date_or_time.strip() or "the next few days"
        return (
            f"I have openings around {requested}. "
            "For example, Monday at 10 AM, Tuesday at 2 PM, and Thursday at 11 AM. "
            "Which option would you like?"
        )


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
    ctx.shutdown(reason="max call duration reached")


async def entrypoint(ctx: JobContext) -> None:
    logger.info("Job started: %s", ctx.job.id)

    # Join the room first, so the caller already in the room is detected at once
    # (the caller is present before the agent is dispatched via the token).
    await ctx.connect()

    session = AgentSession()
    try:
        await session.start(agent=DentalReceptionist(), room=ctx.room)
    except Exception:
        if not FALLBACK_MODEL or FALLBACK_MODEL == MODEL_NAME:
            raise
        logger.exception("Primary model %s failed; retrying with %s", MODEL_NAME, FALLBACK_MODEL)
        session = AgentSession()
        await session.start(agent=DentalReceptionist(FALLBACK_MODEL), room=ctx.room)

    participant = await ctx.wait_for_participant()
    logger.info("Patient joined the room: %s", participant.identity)

    session.generate_reply(
        instructions=(
            "The caller just joined. Introduce yourself as Maya from Cordexa Dental "
            "and ask how you can help in a single friendly sentence."
        )
    )
    logger.info("Maya session is live in room '%s'", ctx.room.name)

    task = asyncio.create_task(_enforce_call_limit(ctx, session))
    _background_tasks.add(task)  # keep a reference so it is not garbage collected
    task.add_done_callback(_background_tasks.discard)


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name="dental-receptionist",
        )
    )
