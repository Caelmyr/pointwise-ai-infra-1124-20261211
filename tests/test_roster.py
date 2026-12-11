from flowquilt.exercise import declaration
from flowquilt.validation import InputError
from tests import WindowCase


class TestRoster(WindowCase):
    def test_canonicalizes_group_members_and_roster_transport(self):
        value = declaration("shift", 4)
        first = self.invoke("declare", value)
        value["marks"].reverse()
        value["cohorts"].reverse()
        for group in value["cohorts"]:
            group["members"].reverse()
        self.assertEqual(self.invoke("declare", value), first)

    def test_used_roster_cannot_drop_the_required_units(self):
        self.declare()
        with self.assertRaisesRegex(InputError, "different roster"):
            self.invoke("declare", declaration("shift", 3))

    def test_foreign_group_membership_rejected_atomically(self):
        value = declaration("shift", 4)
        value["cohorts"][0]["members"].append("outside")
        with self.assertRaisesRegex(InputError, "distinct traces"):
            self.invoke("declare", value)
        with self.assertRaises(InputError):
            self.invoke("roster", window="shift")

    def test_state_order_is_part_of_identity(self):
        value = declaration("shift", 4)
        self.invoke("declare", value)
        value["states"].reverse()
        with self.assertRaisesRegex(InputError, "different roster"):
            self.invoke("declare", value)

    def test_timing_counts_expected_coordinates(self):
        self.declare(count=6)
        outcome = self.invoke("timing", window="shift")
        self.assertEqual(outcome["by_site"], {"east": 3, "west": 3})
        self.assertEqual(outcome["steps"], 24)

    def test_mark_page_is_stable_under_site_filter(self):
        self.declare(count=8)
        first = self.invoke("marks", window="shift", site="west", limit=2)
        second = self.invoke("marks", window="shift", site="west", after=first["next"])
        self.assertTrue(first["more"])
        self.assertEqual([row["trace"] for row in second["marks"]], ["t04", "t06"])
        self.assertFalse(second["more"])

    def test_bad_minimum_does_not_create_a_window(self):
        value = declaration("shift", 4)
        with self.assertRaisesRegex(InputError, "minimum"):
            self.invoke("declare", dict(value, minimum=1))
        self.assertEqual(self.invoke("declare", value)["minimum"], 2)
