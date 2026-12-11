from contextlib import redirect_stdout
from io import StringIO
import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

from flowquilt.__main__ import main
from flowquilt.transport import Server
from flowquilt.validation import InputError
from flowquilt.worktop import Worktop
from tests import WindowCase


class TestReel(WindowCase):
    def test_failing_transaction_returns_to_last_page(self):
        self.declare()
        with self.assertRaises(RuntimeError):
            with self.worktop.reel.open("shift", write=True) as book:
                book.add("scratch", "first", {"scratch": 1})
                raise RuntimeError("simulated exit")
        self.assertEqual(self.invoke("count", window="shift")["counts"], {"roster": 1})

    def test_journal_cursor_survives_reopen(self):
        self.chart()
        first = self.invoke("journal", window="shift", limit=2)
        self.worktop = Worktop(self.home)
        second = self.invoke("journal", window="shift", after=first["after"])
        self.assertTrue(first["more"])
        self.assertIn("release", [item["action"] for item in second["events"]])
        self.assertGreater(second["events"][0]["seq"], first["after"])

    def test_cli_reads_preexisting_reel(self):
        self.chart()
        captured = StringIO()
        with redirect_stdout(captured):
            status = main(["--reel", str(self.home), "roster", "shift"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(captured.getvalue())["states"], ["A", "B", "C"])

    def test_missing_receipt_has_404_semantics(self):
        self.chart()
        with self.assertRaises(InputError) as outcome:
            self.invoke("receipt", window="shift", request="nonexistent")
        self.assertEqual(outcome.exception.status, 404)

    def test_reel_keys_are_scoped_by_window(self):
        self.chart()
        self.send()
        self.declare("another")
        self.assertNotIn("delivery", self.invoke("count", window="another")["counts"])

    def test_http_lists_routes_and_rejects_repeated_window(self):
        self.chart()
        with Server(("127.0.0.1", 0), self.worktop) as server:
            listener = Thread(
                target=server.serve_forever, kwargs={"poll_interval": 0.01}
            )
            listener.start()
            site = f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(site + "/routes", timeout=3) as table:
                    self.assertIn("/api/deliver", json.load(table)["POST"])
                with self.assertRaises(HTTPError) as invalid:
                    urlopen(site + "/api/report?window=shift&window=x", timeout=3)
                self.assertEqual(invalid.exception.code, 400)
                invalid.exception.close()
            finally:
                server.shutdown()
                listener.join(timeout=3)

    def test_milestones_record_first_and_last_write(self):
        self.chart()
        self.send()
        page = self.invoke("register", window="shift")["milestones"]
        by_action = {entry["action"]: entry for entry in page}
        self.assertEqual(by_action["tile"]["count"], 16)
        self.assertLess(by_action["seal"]["last"], by_action["delivery"]["first"])
        self.assertEqual(by_action["delivery"]["latest_identity"], "first")

    def test_safe_lookup_returns_public_receipt_only(self):
        self.chart()
        receipt = self.send()
        found = self.invoke(
            "locate", window="shift", action="delivery", identity="first"
        )
        self.assertEqual(found["entry"], receipt)
        self.assertNotIn("members", found["entry"])
        with self.assertRaisesRegex(InputError, "does not publish"):
            self.invoke("locate", window="shift", action="roster", identity="only")

    def test_journal_supports_empty_tail_page(self):
        self.declare()
        page = self.invoke("journal", window="shift")
        tail = self.invoke("journal", window="shift", after=page["after"])
        self.assertEqual(tail["events"], [])
        self.assertFalse(tail["more"])
        self.assertEqual(tail["after"], page["after"])
