from flowquilt.current.service import describe
from flowquilt.validation import InputError
from tests import WindowCase


class TestCurrent(WindowCase):
    def test_boundaries_do_not_invent_legs_between_traces(self):
        data = describe(["A", "B", "C"], ["AB", "CA"])
        self.assertEqual(data["legs"], 2)
        self.assertEqual(
            [(r["from"], r["to"]) for r in data["directional_legs"]],
            [("A", "B"), ("C", "A")],
        )

    def test_first_to_last_edges_include_self_loops(self):
        data = describe(["A", "B", "C"], ["ABBA"])
        self.assertEqual(data["occupancy"], {"A": 1, "B": 2, "C": 0})
        self.assertEqual(
            data["crossings"],
            [{"count": 2, "states": ["A", "B"]}, {"count": 1, "states": ["B", "B"]}],
        )

    def test_diagnostics_requires_a_seal(self):
        self.declare()
        with self.assertRaisesRegex(InputError, "Seal the complete"):
            self.invoke("report", window="shift")

    def test_compare_retains_equal_marginals(self):
        self.sealed("quiet")
        self.sealed("incident", "forward")
        read = self.invoke("compare", first="quiet", second="incident")
        self.assertTrue(read["equal_occupancy"] and read["equal_crossings"])
        self.assertNotEqual(
            self.invoke("report", window="quiet")["directional_legs"],
            self.invoke("report", window="incident")["directional_legs"],
        )

    def test_recount_only_counts_the_template_units(self):
        all_units = self.sealed()
        subset = self.invoke("recount", window="shift", group="narrow")
        self.assertEqual(subset["traces"], 2)
        self.assertEqual(subset["legs"], 6)
        self.assertEqual(subset["evidence"], all_units["digest"])

    def test_site_groups_keep_trace_boundaries(self):
        self.sealed()
        split = self.invoke("spread", window="shift")["sites"]
        self.assertEqual(split["west"]["legs"], 6)
        self.assertEqual(split["east"]["legs"], 6)
        self.assertNotEqual(
            split["east"]["directional_legs"], split["west"]["directional_legs"]
        )

    def test_matrix_gives_direction_with_zero_support_cells(self):
        seal = self.sealed(mode="forward")
        matrix = self.invoke("matrix", window="shift")
        self.assertEqual(matrix["evidence"], seal["digest"])
        records = {row["from"]: row for row in matrix["rows"]}
        self.assertEqual(records["A"]["counts"], {"A": 0, "B": 4, "C": 0})
        self.assertEqual(records["C"]["outbound"], 4)
        self.assertEqual(records["B"]["counts"]["C"], 4)

    def test_slices_do_not_interleave_the_first_and_last_legs(self):
        self.sealed(mode="forward")
        report = self.invoke("slices", window="shift", count=1, group="narrow")
        self.assertEqual(report["trace_count"], 2)
        self.assertEqual(
            report["views"]["leading"]["directional_legs"],
            [dict(count=2, **{"from": "A", "to": "B"})],
        )
        self.assertEqual(
            report["views"]["trailing"]["directional_legs"],
            [dict(count=2, **{"from": "C", "to": "A"})],
        )
        self.assertEqual(report["views"]["trailing"]["legs"], 2)

    def test_slices_with_width_greater_than_trace_preserve_all_observations(self):
        self.sealed()
        report = self.invoke("slices", window="shift", count=20)
        self.assertEqual(report["views"]["leading"], report["views"]["trailing"])
        self.assertEqual(report["views"]["leading"]["legs"], 12)
