"""Regression tests for the token server and worker. No network or API keys needed."""
import asyncio
import base64
import http.client
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from unittest import mock

os.environ.update(
    LIVEKIT_API_KEY="testkey",
    LIVEKIT_API_SECRET="s" * 40,
    LIVEKIT_URL="wss://example.livekit.cloud",
    RATE_LIMIT_PER_MINUTE="3",
)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
import token_server  # noqa: E402

THURSDAY = datetime(2026, 12, 24, 10, 0)


class TokenServerHttp(unittest.TestCase):
    def setUp(self):
        token_server._rate_hits.clear()
        self.server = token_server.create_server(port=0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        self.addCleanup(conn.close)
        conn.request("GET", path)
        res = conn.getresponse()
        return res.status, res.read()

    def test_missing_credentials_return_a_readable_500(self):
        with mock.patch.object(token_server, "LIVEKIT_URL", ""):
            status, body = self.get("/api/token")
        self.assertEqual(status, 500)
        self.assertIn("error", json.loads(body))

    def test_question_first_is_marked_in_the_token(self):
        def attributes(path):
            token = json.loads(self.get(path)[1])["token"].split(".")[1]
            return json.loads(base64.urlsafe_b64decode(token + "==")).get("attributes") or {}

        self.assertEqual(attributes("/api/token?start=question"), {agent.QUESTION_FIRST_ATTRIBUTE: "true"})
        self.assertEqual(attributes("/api/token"), {})

    def test_internal_errors_are_not_sent_to_the_browser(self):
        with mock.patch.object(token_server, "AccessToken", side_effect=RuntimeError("secret detail")):
            status, body = self.get("/api/token")
        self.assertEqual(status, 500)
        self.assertNotIn(b"secret detail", body)

    def test_idle_connection_does_not_block_other_requests(self):
        idle = socket.create_connection(("127.0.0.1", self.server.server_port))
        self.addCleanup(idle.close)
        self.assertEqual(self.get("/style.css")[0], 200)

    def test_sibling_folder_with_same_prefix_is_not_served(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "frontend"
            root.mkdir()
            secret = Path(tmp) / "frontend-private"
            secret.mkdir()
            (secret / "x.txt").write_text("private")
            with mock.patch.object(token_server, "FRONTEND_DIR", root):
                self.assertEqual(self.get("/../frontend-private/x.txt")[0], 403)


class AgentNames(unittest.TestCase):
    def test_local_worker_never_shares_the_production_name(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("AGENT_NAME", None)
            self.assertEqual(agent.resolve_agent_name(["agent.py", "start"]), "dental-receptionist")
            self.assertEqual(agent.resolve_agent_name(["agent.py", "dev"]), token_server.DEFAULT_AGENT_NAME)
            self.assertNotEqual(token_server.DEFAULT_AGENT_NAME, "dental-receptionist")
            os.environ["AGENT_NAME"] = "custom"
            self.assertEqual(agent.resolve_agent_name(["agent.py", "dev"]), "custom")


class Availability(unittest.TestCase):
    def test_closed_on_sunday(self):
        reply = agent.describe_openings("Sunday morning", THURSDAY)
        self.assertIn("closed on Sundays", reply)
        self.assertNotIn("Sunday,", reply)

    def test_named_day_and_real_dates(self):
        reply = agent.describe_openings("Tuesday afternoon", THURSDAY)
        self.assertIn("Tuesday, December 29", reply)
        self.assertNotIn("AM", reply)

    def test_a_specific_date_can_be_checked(self):
        self.assertIn("Wednesday, January 20", agent.describe_openings("2027-01-20", THURSDAY))

    def test_never_offers_a_past_time(self):
        late = datetime(2026, 12, 24, 17, 30)
        self.assertNotIn("December 24", agent.describe_openings("", late))
        self.assertIn("no openings left", agent.describe_openings("today", late))

    def test_maya_knows_todays_date(self):
        self.assertIn("Thursday, December 24, 2026", agent.build_instructions(THURSDAY))


class Bookings(unittest.TestCase):
    """THURSDAY is December 24, 2026, so the 30th is a Wednesday."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "appointments.json"
        self.publish = mock.AsyncMock()
        for name, value in (
            ("APPOINTMENTS_FILE", self.path),
            ("clinic_now", lambda: THURSDAY),
            ("_publish_booking_event", self.publish),
        ):
            patcher = mock.patch.object(agent, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def book(self, name="Jane Doe", date="2026-12-30", time="11:00", caller=None):
        caller = caller or agent.DentalReceptionist()
        return asyncio.run(caller.book_appointment(patient_name=name, date=date, time=time))

    def saved(self):
        return [(a["name"], a["start"]) for a in agent._load_appointments()]

    def test_saves_a_full_date_and_one_reference(self):
        reply = self.book()
        booking = agent._load_appointments()[0]
        self.assertEqual(booking["time"], "Wednesday, December 30 at 11 AM")
        self.assertIn(booking["time"], reply)
        self.assertIn(booking["id"], reply)
        self.publish.assert_awaited_once_with(booking["id"], "Jane Doe", booking["time"])

    def test_refuses_a_taken_slot_and_offers_others(self):
        self.book()
        reply = self.book(name="Sam Lee")
        self.assertIn("already taken", reply)
        self.assertIn("Wednesday, December 30 at 2 PM", reply)
        self.assertNotIn("at 11 AM", reply)
        self.assertEqual(self.saved(), [("Jane Doe", "2026-12-30T11:00")])
        self.assertEqual(self.publish.await_count, 1)

    def test_refuses_an_overlapping_time(self):
        self.book()
        self.assertIn("already taken", self.book(name="Sam Lee", time="11:30"))
        self.assertIn("already taken", self.book(name="Sam Lee", time="10:15"))
        self.assertIn("confirmed", self.book(name="Sam Lee", time="12:00"))

    def test_same_time_on_another_week_is_free(self):
        self.book()
        self.assertIn("confirmed", self.book(name="Sam Lee", date="2027-01-06"))

    def test_repeating_a_booking_does_not_duplicate_it(self):
        first, again = self.book(), self.book(name="jane doe")
        self.assertEqual(first.split("reference is ")[1][:10], again.split("reference is ")[1][:10])
        self.assertEqual(len(self.saved()), 1)

    def test_changing_the_time_in_a_call_frees_the_old_slot(self):
        caller = agent.DentalReceptionist()
        self.book(caller=caller)
        self.book(caller=caller, time="14:00")
        self.assertEqual(self.saved(), [("Jane Doe", "2026-12-30T14:00")])
        self.assertIn("confirmed", self.book(name="Sam Lee"))

    def test_a_failed_change_keeps_the_original(self):
        self.book(name="Sam Lee", time="14:00")
        caller = agent.DentalReceptionist()
        self.book(caller=caller)
        self.assertIn("already taken", self.book(caller=caller, time="14:00"))
        self.assertIn(("Jane Doe", "2026-12-30T11:00"), self.saved())

    def test_one_call_can_book_two_people(self):
        caller = agent.DentalReceptionist()
        self.book(caller=caller)
        self.book(caller=caller, name="Tom Doe", time="14:00")
        self.assertEqual(len(self.saved()), 2)

    def test_refuses_closed_and_past_times(self):
        self.assertIn("closed on Sundays", self.book(date="2026-12-27"))
        self.assertIn("outside office hours", self.book(time="07:00"))
        self.assertIn("outside office hours", self.book(time="17:30"))
        self.assertIn("outside office hours", self.book(date="2026-12-26", time="13:30"))
        self.assertIn("already passed", self.book(date="2026-12-24", time="09:00"))
        self.assertIn("valid date", self.book(date="Wednesday", time="11 AM"))
        self.assertEqual(self.saved(), [])

    def test_two_callers_at_the_same_moment(self):
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(lambda i: self.book(name=f"Caller {i}"), range(8)))
        self.assertEqual(sum("confirmed" in r for r in replies), 1)
        self.assertEqual(len(self.saved()), 1)

    def test_a_lock_left_by_a_crash_does_not_block_bookings(self):
        lock = self.path.with_suffix(".lock")
        lock.touch()
        os.utime(lock, (1, 1))
        self.assertIn("confirmed", self.book())
        self.assertFalse(lock.exists())

    def test_taken_slots_are_not_offered(self):
        self.book()
        reply = asyncio.run(agent.DentalReceptionist().check_availability(date_or_time="Wednesday morning"))
        self.assertIn("at 9 AM", reply)
        self.assertNotIn("at 11 AM", reply)

    def test_older_bookings_without_a_date_still_load(self):
        self.path.write_text(json.dumps([{"name": "Old", "time": "Tuesday at 2 PM"}]), encoding="utf-8")
        self.assertIn("confirmed", self.book())
        self.assertEqual(len(agent._load_appointments()), 2)

    def test_unreadable_file_is_kept_not_overwritten(self):
        self.path.write_bytes(b"\xff\xfe{broken")
        self.book()
        self.assertEqual(len(agent._load_appointments()), 1)
        backups = list(self.path.parent.glob("appointments.corrupt-*.json"))
        self.assertEqual(backups[0].read_bytes(), b"\xff\xfe{broken")


class CallLimit(unittest.TestCase):
    def test_time_limit_disconnects_the_caller_too(self):
        ctx = mock.MagicMock()
        ctx.delete_room = mock.AsyncMock()
        with mock.patch.object(agent, "MAX_CALL_SECONDS", 1), mock.patch.object(
            agent.asyncio, "sleep", mock.AsyncMock()
        ):
            asyncio.run(agent._enforce_call_limit(ctx, mock.MagicMock()))
        ctx.delete_room.assert_awaited_once()
        ctx.shutdown.assert_called_once()


class OpeningTheConversation(unittest.TestCase):
    def open(self, attributes, message_arrives):
        async def run():
            got_message = asyncio.Event()
            if message_arrives:
                got_message.set()
            session = mock.MagicMock()
            with mock.patch.object(agent, "QUESTION_WAIT_SECONDS", 0.01):
                await agent._open_conversation(session, attributes, got_message)
            return session.generate_reply.call_count

        return asyncio.run(run())

    def test_greets_only_when_no_question_is_coming(self):
        question_first = {agent.QUESTION_FIRST_ATTRIBUTE: "true"}
        self.assertEqual(self.open({}, False), 1)
        self.assertEqual(self.open(question_first, True), 0)
        self.assertEqual(self.open(question_first, False), 1)


if __name__ == "__main__":
    unittest.main()
