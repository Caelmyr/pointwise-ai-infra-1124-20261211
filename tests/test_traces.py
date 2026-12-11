from flowquilt.exercise import piece
from flowquilt.validation import InputError
from flowquilt.worktop import Worktop
from tests import WindowCase


class TestTraces(WindowCase):
    def test_conflict_rolls_back_preceding_coordinate(self):
        self.declare()
        self.load(piece("t01", "A"))
        with self.assertRaisesRegex(InputError, "already read differently"):
            self.load(piece("t00", "BA"), piece("t01", "B"), name="conflicts")
        self.assertEqual(
            self.invoke("stripe", window="shift", trace="t00")["states"], []
        )
        self.assertEqual(self.invoke("count", window="shift")["counts"]["bundle"], 1)

    def test_missing_coordinate_prevents_seal(self):
        self.declare(count=1)
        self.load(piece("t00", "A"), piece("t00", "CA", 2))
        self.assertEqual(
            self.invoke("gaps", window="shift")["missing"], {"t00": [[1, 2]]}
        )
        with self.assertRaisesRegex(InputError, "missing coordinates"):
            self.invoke("seal", window="shift")
        self.load(piece("t00", "B", 1), name="final")
        self.assertEqual(self.invoke("seal", window="shift")["complete"], 1)

    def test_equivalent_repacking_has_same_seal(self):
        first = self.sealed(mode="forward")
        self.worktop = Worktop(self.home / "alt")
        self.declare()
        cuts = [piece(f"t{i:02}", "CA", 2) for i in range(4)]
        self.load(*reversed(cuts))
        self.load(*[piece(f"t{i:02}", "ABC") for i in range(4)], name="rest")
        self.assertEqual(self.invoke("seal", window="shift"), first)

    def test_sealed_bundle_retry_returns_prior_ticket(self):
        self.declare(count=1)
        first = self.load(piece("t00", "ABCA"))
        self.invoke("seal", window="shift")
        self.assertEqual(self.load(piece("t00", "AB"), piece("t00", "CA", 2)), first)
        with self.assertRaisesRegex(InputError, "already sealed"):
            self.load(piece("t00", "ABCA"), name="other")

    def test_foreign_trace_cannot_share_a_window(self):
        self.declare(count=1)
        with self.assertRaisesRegex(InputError, "outside the declared"):
            self.load(piece("t80", "ABCA"))
        self.assertEqual(self.invoke("count", window="shift")["counts"], {"roster": 1})

    def test_exact_overlap_counts_once(self):
        self.declare(count=1)
        first = self.load(piece("t00", "ABC"), piece("t00", "BCA", 1))
        self.assertEqual(first["added"], 4)
        self.assertEqual(
            self.invoke("bundle", window="shift", bundle="transport"), first
        )
        self.assertEqual(
            self.invoke("stripe", window="shift", trace="t00")["present"], [[0, 4]]
        )

    def test_equal_values_in_two_distinct_coordinates_are_two_witnesses(self):
        self.declare(count=1)
        first = self.load(piece("t00", "AA"))
        second = self.load(piece("t00", "AA", 2), name="second")
        self.assertEqual(first["coordinates"] + second["coordinates"], 4)
        self.assertEqual(self.invoke("seal", window="shift")["complete"], 1)
        self.assertEqual(self.invoke("report", window="shift")["legs"], 3)

    def test_packet_reuse_cannot_supplement_only_one_mismatch(self):
        self.declare(count=1)
        self.load(piece("t00", "ABC"))
        with self.assertRaisesRegex(InputError, "different coordinates"):
            self.load(piece("t00", "ABCA"))
        self.assertEqual(
            self.invoke("gaps", window="shift")["missing"], {"t00": [[3, 4]]}
        )
