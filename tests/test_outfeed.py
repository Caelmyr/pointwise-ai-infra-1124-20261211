from flowquilt.validation import InputError
from flowquilt.worktop import Worktop
from tests import WindowCase


class TestOutfeed(WindowCase):
    def setUp(self):
        super().setUp()
        self.chart()

    def test_chart_keeps_member_identities_out_of_delivery(self):
        receipt = self.send()
        self.assertEqual(set(receipt["contents"]), {"traces", "aggregate"})
        self.assertNotIn("t00", str(receipt))
        self.assertEqual(receipt["contents"]["traces"], 4)

    def test_reopen_replays_first_contributors_after_withdrawal(self):
        first = self.send()
        self.withdraw("t00", "t01")
        self.worktop = Worktop(self.home)
        self.assertEqual(self.send(), first)
        later = self.send(request="another")
        self.assertEqual(later["contents"]["traces"], 2)
        self.assertEqual(self.invoke("receipt", window="shift", request="first"), first)

    def test_request_id_conflict_never_changes_first_receipt(self):
        first = self.send()
        with self.assertRaisesRegex(InputError, "already names"):
            self.send(group="narrow")
        self.assertEqual(self.invoke("pages", window="shift")["records"], [first])

    def test_wrong_outlet_cannot_show_raw_clips(self):
        with self.assertRaisesRegex(InputError, "other outlet"):
            self.send(route="vault")
        self.assertFalse(self.invoke("pages", window="shift")["records"])

    def test_ready_is_read_only_and_observes_current_withdrawal(self):
        self.withdraw("t00")
        result = self.invoke("ready", window="shift", group="full", route="chart")
        self.assertEqual(result["count"], 3)
        self.assertFalse(self.invoke("pages", window="shift")["records"])

    def test_empty_template_never_records_a_delivery(self):
        self.withdraw("t00", "t01")
        with self.assertRaisesRegex(InputError, "No eligible traces"):
            self.send(group="narrow")
        self.assertEqual(
            self.invoke("pages", window="shift")["counts"], {"chart": 0, "vault": 0}
        )

    def test_receipt_recheck_keeps_original_digest_after_member_change(self):
        ticket = self.send()
        self.withdraw("t00")
        original = self.invoke("receipt-check", window="shift", request="first")
        self.assertTrue(original["matches_frozen_release"])
        self.assertEqual(original["receipt"], ticket["receipt"])
        self.assertEqual(self.invoke("outfeed-ledger", window="shift")["delivered"], 1)

    def test_delivery_index_counts_templates_after_restarts(self):
        self.send(group="narrow", request="first")
        self.send(group="full", request="other")
        self.worktop = Worktop(self.home)
        report = self.invoke("outfeed-ledger", window="shift")
        self.assertEqual(report["delivered"], 2)
        self.assertEqual([row["group"] for row in report["groups"]], ["full", "narrow"])
        self.assertEqual(
            [row["latest"] for row in report["groups"]], ["other", "first"]
        )
        self.assertEqual([row["vault"] for row in report["groups"]], [0, 0])
