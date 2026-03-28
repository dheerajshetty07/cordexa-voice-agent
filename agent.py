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
import logging
from pathlib import Path

from dotenv import load_dotenv
from livekit.agents import Agent, AgentSession, JobContext, WorkerOptions, cli, llm
from livekit.plugins import google

load_dotenv(dotenv_path=".env.local")

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
logger = logging.getLogger("dental-receptionist")

APPOINTMENTS_FILE = Path(__file__).with_name("appointments.json")
MODEL_NAME = "gemini-3.1-flash-live-preview"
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


class DentalReceptionist(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=INSTRUCTIONS,
            llm=google.realtime.RealtimeModel(
                model=MODEL_NAME,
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

        clean_name = patient_name.strip()
        clean_time = appointment_time.strip()

        if not clean_name or not clean_time:
            return "I still need both the patient's name and the preferred appointment time."

        appointments = _load_appointments()
        appointments.append({"name": clean_name, "time": clean_time})
        _save_appointments(appointments)

        logger.info("Booked appointment for %s at %s", clean_name, clean_time)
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


async def entrypoint(ctx: JobContext) -> None:
    logger.info("Job started: %s", ctx.job.id)

    session = AgentSession()
    await session.start(agent=DentalReceptionist(), room=ctx.room)
    await ctx.connect()

    participant = await ctx.wait_for_participant()
    logger.info("Patient joined the room: %s", participant.identity)

    session.generate_reply(
        instructions=(
            "The caller just joined. Introduce yourself as Maya from Cordexa Dental "
            "and ask how you can help in a single friendly sentence."
        )
    )
    logger.info("Maya session is live in room '%s'", ctx.room.name)


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name="dental-receptionist",
        )
    )
