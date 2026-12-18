"""
clinic_data.py — Mock dental clinic data and booking logic.

NOTE: Not used by the live agent (agent.py has its own inline tools). Kept (in reference/) as
reference data for Phase 3, when booking moves to the n8n orchestrator.

This module provides:
  - CLINIC_INFO: static FAQ data (hours, location, services, insurance)
  - AVAILABLE_SLOTS: pre-generated appointment slots for the next 7 days
  - get_clinic_info(): keyword-based FAQ lookup
  - check_availability(): find open slots near a requested date/time
  - book_appointment(): reserve a slot and persist to bookings.json
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

# ─── Paths ─────────────────────────────────────────────────────────────────────
BOOKINGS_FILE = Path(__file__).parent / "bookings.json"

# ─── Static Clinic Information ─────────────────────────────────────────────────
CLINIC_INFO = {
    "name": "Cordexa Dental Clinic",
    "address": "742 Evergreen Terrace, Suite 200, Springfield, IL 62704",
    "phone": "(555) 234-5678",
    "email": "hello@cordexadental.com",
    "hours": {
        "Monday-Friday": "8:00 AM – 6:00 PM",
        "Saturday": "9:00 AM – 2:00 PM",
        "Sunday": "Closed",
    },
    "services": [
        "General checkups and cleanings",
        "Teeth whitening",
        "Dental fillings and crowns",
        "Root canal treatment",
        "Orthodontics and Invisalign",
        "Pediatric dentistry",
        "Emergency dental care",
        "Dental implants",
    ],
    "insurance_note": (
        "We accept most major dental insurance plans including Delta Dental, "
        "Cigna, Aetna, MetLife, and Guardian. We also offer a self-pay "
        "discount of 15% for patients without insurance. Please bring your "
        "insurance card to your first visit."
    ),
    "new_patient_info": (
        "New patients should arrive 15 minutes early to complete paperwork. "
        "Please bring a valid photo ID and your insurance card. "
        "A new patient exam and cleaning typically takes about 60 minutes."
    ),
}


def _generate_available_slots() -> list[dict]:
    """Generate realistic appointment slots for the next 7 weekdays."""
    slots = []
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    # Walk forward through the next 10 calendar days, pick weekdays
    days_added = 0
    day_offset = 1
    while days_added < 7:
        candidate = today + timedelta(days=day_offset)
        day_offset += 1
        # Skip Sunday (6)
        if candidate.weekday() == 6:
            continue
        days_added += 1

        # Saturday has fewer slots
        if candidate.weekday() == 5:  # Saturday
            hours = [9, 10, 11, 13]
        else:
            hours = [8, 9, 10, 11, 13, 14, 15, 16, 17]

        for hour in hours:
            slot_time = candidate.replace(hour=hour, minute=0)
            slots.append({
                "datetime": slot_time.strftime("%Y-%m-%d %H:%M"),
                "display": slot_time.strftime("%A, %B %d at %I:%M %p"),
                "booked": False,
            })

    return slots


# Generate slots once at module load
AVAILABLE_SLOTS = _generate_available_slots()


# ─── Bookings Persistence ──────────────────────────────────────────────────────
def _load_bookings() -> list[dict]:
    """Load bookings from JSON file, or return empty list."""
    if BOOKINGS_FILE.exists():
        try:
            return json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _save_bookings(bookings: list[dict]) -> None:
    """Persist bookings to JSON file."""
    BOOKINGS_FILE.write_text(
        json.dumps(bookings, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


# ─── Public API ────────────────────────────────────────────────────────────────
def get_clinic_info(question: str) -> str:
    """
    Answer a clinic FAQ based on keyword matching.

    Args:
        question: The user's question about the clinic.

    Returns:
        A helpful answer string.
    """
    q = question.lower()

    if any(w in q for w in ["hour", "open", "close", "time", "schedule", "when"]):
        hours_str = "\n".join(
            f"  {day}: {time}" for day, time in CLINIC_INFO["hours"].items()
        )
        return f"Our hours are:\n{hours_str}"

    if any(w in q for w in ["location", "address", "where", "find", "directions"]):
        return f"We're located at {CLINIC_INFO['address']}. You can reach us at {CLINIC_INFO['phone']}."

    if any(w in q for w in ["service", "offer", "do you do", "treatment", "procedure"]):
        services = "\n".join(f"  • {s}" for s in CLINIC_INFO["services"])
        return f"We offer the following services:\n{services}"

    if any(w in q for w in ["insurance", "pay", "cost", "price", "accept", "coverage"]):
        return CLINIC_INFO["insurance_note"]

    if any(w in q for w in ["new patient", "first visit", "first time", "paperwork"]):
        return CLINIC_INFO["new_patient_info"]

    if any(w in q for w in ["phone", "call", "contact", "email", "reach"]):
        return (
            f"You can reach us at {CLINIC_INFO['phone']} "
            f"or email {CLINIC_INFO['email']}."
        )

    if any(w in q for w in ["emergency", "urgent", "pain", "broken"]):
        return (
            "For dental emergencies, we offer same-day emergency appointments. "
            f"Please call us immediately at {CLINIC_INFO['phone']}."
        )

    # Fallback — return general info
    return (
        f"Thanks for asking! {CLINIC_INFO['name']} is located at "
        f"{CLINIC_INFO['address']}. Our phone number is {CLINIC_INFO['phone']}. "
        f"We're open Monday through Friday 8 AM to 6 PM, and Saturday 9 AM to 2 PM. "
        f"Is there something specific I can help you with?"
    )


def check_availability(date_or_time: str) -> str:
    """
    Check available appointment slots matching the user's request.

    Args:
        date_or_time: A date, day name, or time the user is interested in.
                      Examples: "tomorrow", "Monday", "March 30", "afternoon"

    Returns:
        A string listing available slots or suggesting alternatives.
    """
    query = date_or_time.lower()
    booked_times = {b["time"] for b in _load_bookings()}

    # Find matching unbooked slots
    matches = []
    for slot in AVAILABLE_SLOTS:
        if slot["booked"] or slot["datetime"] in booked_times:
            continue
        display_lower = slot["display"].lower()
        dt_lower = slot["datetime"].lower()
        if (
            query in display_lower
            or query in dt_lower
            or any(word in display_lower for word in query.split())
        ):
            matches.append(slot)

    if matches:
        slot_list = "\n".join(f"  • {s['display']}" for s in matches[:5])
        return f"Here are the available slots:\n{slot_list}\nWould any of these work for you?"

    # No exact match — offer the next 3 available slots
    available = [
        s for s in AVAILABLE_SLOTS
        if not s["booked"] and s["datetime"] not in booked_times
    ]
    if available:
        suggestions = "\n".join(f"  • {s['display']}" for s in available[:3])
        return (
            f"I couldn't find an exact match for '{date_or_time}', "
            f"but here are some upcoming openings:\n{suggestions}\n"
            f"Would any of these work instead?"
        )

    return "I'm sorry, we're fully booked for the upcoming week. Would you like me to add you to our waitlist?"


def book_appointment(patient_name: str, appointment_time: str) -> dict:
    """
    Book an appointment for a patient.

    Args:
        patient_name: Full name of the patient.
        appointment_time: The selected time slot (should match a slot from check_availability).

    Returns:
        A dict with booking confirmation details, or an error.
    """
    bookings = _load_bookings()
    booked_times = {b["time"] for b in bookings}

    # Find the matching slot
    matched_slot = None
    for slot in AVAILABLE_SLOTS:
        if (
            appointment_time.lower() in slot["display"].lower()
            or appointment_time in slot["datetime"]
        ):
            if slot["datetime"] not in booked_times and not slot["booked"]:
                matched_slot = slot
                break

    if not matched_slot:
        # Try partial match
        for slot in AVAILABLE_SLOTS:
            if not slot["booked"] and slot["datetime"] not in booked_times:
                if any(
                    word in slot["display"].lower()
                    for word in appointment_time.lower().split()
                ):
                    matched_slot = slot
                    break

    if not matched_slot:
        return {
            "success": False,
            "message": (
                f"Sorry, I couldn't find an available slot matching "
                f"'{appointment_time}'. Let me check what's available."
            ),
        }

    # Mark as booked
    matched_slot["booked"] = True

    # Create booking record
    booking = {
        "id": f"BK-{len(bookings) + 1001}",
        "patient_name": patient_name.strip().title(),
        "time": matched_slot["datetime"],
        "display_time": matched_slot["display"],
        "booked_at": datetime.now().isoformat(),
        "status": "confirmed",
    }

    bookings.append(booking)
    _save_bookings(bookings)

    return {
        "success": True,
        "booking_id": booking["id"],
        "patient_name": booking["patient_name"],
        "appointment_time": booking["display_time"],
        "message": (
            f"Your appointment has been confirmed! "
            f"Booking ID: {booking['id']}. "
            f"{booking['patient_name']}, you're all set for "
            f"{booking['display_time']}. "
            f"Please arrive 15 minutes early."
        ),
    }
