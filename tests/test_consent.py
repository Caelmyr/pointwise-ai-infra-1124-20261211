from flowquilt.validation import InputError
from flowquilt.worktop import Worktop
from tests import WindowCase


class TestConsent(WindowCase):
    def setUp(self):
        super().setUp()
        self.declare()

    def test_notice_replay_is_idempotent_across_process(self):
        first = self.withdraw("t01", "t00")
        self.worktop = Worktop(self.home)
        self.assertEqual(self.withdraw("t00", "t01"), first)
        self.assertEqual(self.invoke("notices", window="shift")["count"], 1)

    def test_notice_reuse_cannot_expand_original_scope(self):
        self.withdraw("t00")
        with self.assertRaisesRegex(InputError, "different instruction"):
            self.withdraw("t00", "t01")
        self.assertEqual(self.invoke("consent", window="shift")["withdrawn"], 1)

    def test_nonmember_notice_rolls_back_atomically(self):
        with self.assertRaisesRegex(InputError, "same roster"):
            self.withdraw("t00", "t99")
        self.assertEqual(
            self.invoke("eligible", window="shift", group="full")["eligible"],
            ["t00", "t01", "t02", "t03"],
        )

    def test_withdrawals_union_without_double_counting(self):
        self.withdraw("t00", "t01")
        self.withdraw("t01", "t02", notice="more")
        overview = self.invoke("consent", window="shift")
        self.assertEqual((overview["withdrawn"], overview["active"]), (3, 1))
        self.assertEqual(len(self.invoke("notices", window="shift")["notices"]), 2)

    def test_notice_reason_and_exact_group_are_saved(self):
        saved = self.withdraw("t00")
        self.assertEqual(self.invoke("notice", window="shift", notice="remove"), saved)
        ready = self.invoke("eligible", window="shift", group="narrow")
        self.assertEqual(ready, {"group": "narrow", "eligible": ["t01"], "declared": 2})

    def test_receipts_require_valid_window_instead_of_cross_window_consent(self):
        self.declare(window="other")
        self.withdraw("t00")
        self.assertEqual(self.invoke("consent", window="other")["withdrawn"], 0)

    def test_notice_order_uses_store_sequence(self):
        self.withdraw("t00", "t01", notice="z-first")
        self.withdraw("t00", "t02", notice="a-second")
        changes = self.invoke("withdrawal-timeline", window="shift")["changes"]
        self.assertEqual([row["notice"] for row in changes], ["z-first", "a-second"])
        self.assertEqual([row["remaining"] for row in changes], [2, 1])
        self.assertEqual(changes[1]["previously_removed"], 1)
        self.assertIn("full", changes[1]["affected"])

    def test_withdrawal_keeps_actual_prior_contribution_visible_to_cabinet(self):
        self.chart()
        previous = self.send()
        self.withdraw("t00")
        document = self.invoke("footprint", window="shift", trace="t00")
        self.assertFalse(document["eligible"])
        self.assertEqual(document["prior_charts"], 1)
        self.assertEqual(document["requests"], ["first"])
        self.assertEqual(
            self.invoke("receipt", window="shift", request="first"), previous
        )

    def test_unlisted_trace_has_no_footprint(self):
        with self.assertRaisesRegex(InputError, "does not belong"):
            self.invoke("footprint", window="shift", trace="t99")
