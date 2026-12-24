"""Basic tests. Run from the project root:  python -m unittest discover -s tests -v
No network or API keys needed."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.update(
    LIVEKIT_API_KEY="testkey",
    LIVEKIT_API_SECRET="s" * 40,
    LIVEKIT_URL="wss://example.livekit.cloud",
    RATE_LIMIT_PER_MINUTE="3",
)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
import token_server  # noqa: E402


class TokenServerGuards(unittest.TestCase):
    def setUp(self):
        token_server._rate_hits.clear()

    def test_rate_limit_per_ip(self):
        for _ in range(3):
            self.assertFalse(token_server.is_rate_limited("1.1.1.1", now=1000.0))
        self.assertTrue(token_server.is_rate_limited("1.1.1.1", now=1001.0))
        self.assertFalse(token_server.is_rate_limited("2.2.2.2", now=1001.0))
        # window expires after a minute
        self.assertFalse(token_server.is_rate_limited("1.1.1.1", now=1100.0))

    def test_origin_check(self):
        self.assertTrue(token_server.is_origin_allowed(None, "localhost:8080"))
        self.assertTrue(token_server.is_origin_allowed("http://localhost:8080", "localhost:8080"))
        self.assertFalse(token_server.is_origin_allowed("https://evil.example", "localhost:8080"))


class BookingTool(unittest.TestCase):
    def test_book_appointment_validates_and_saves(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent.APPOINTMENTS_FILE = Path(tmp) / "appointments.json"
            receptionist = agent.DentalReceptionist()
            book = receptionist.book_appointment

            async def fake_publish(*args):
                return None

            agent._publish_booking_event = fake_publish
            result = asyncio.run(book(patient_name="  ", date="2099-01-06", time="14:00"))
            self.assertIn("still need", result)
            self.assertEqual(agent._load_appointments(), [])

            result = asyncio.run(book(patient_name="Jane Doe", date="2099-01-06", time="14:00"))
            self.assertIn("confirmed", result)
            self.assertEqual(agent._load_appointments()[0]["name"], "Jane Doe")

    def test_corrupt_file_falls_back_to_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent.APPOINTMENTS_FILE = Path(tmp) / "appointments.json"
            agent.APPOINTMENTS_FILE.write_text("{not json", encoding="utf-8")
            self.assertEqual(agent._load_appointments(), [])


if __name__ == "__main__":
    unittest.main()
