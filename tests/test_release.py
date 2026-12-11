from flowquilt.release.ticket import make_ticket
from flowquilt.validation import InputError, fingerprint
from tests import WindowCase


class TestRelease(WindowCase):
    def remote(self, route="vault"):
        with self.worktop.reel.open("shift") as book:
            return make_ticket(
                book.need("roster"), self.worktop.current.summary(book), route
            )

    def test_newsprint_ordinary_authorization_is_repeatable(self):
        issued = self.chart()
        self.assertEqual(
            self.invoke("release", window="shift")["authorization"], issued
        )
        self.assertEqual(self.invoke("issue", window="shift"), issued)
        self.assertEqual(issued["route"], "chart")

    def test_ready_after_seal_without_issued_outlet(self):
        self.sealed()
        result = self.invoke("outlets", window="shift")
        self.assertIsNone(result["route"])
        self.assertTrue(result["sealed"])

    def test_opposite_outlet_cannot_be_installed(self):
        self.chart()
        with self.assertRaisesRegex(InputError, "Only one route"):
            self.invoke("attach", window="shift", ticket=self.remote())

    def test_external_authorization_round_trip(self):
        self.sealed()
        ticket = self.remote()
        installed = self.invoke("attach", window="shift", ticket=ticket)
        self.assertEqual(
            installed, self.invoke("attach", window="shift", ticket=ticket)
        )
        self.assertEqual(self.send(route="vault")["authorization"], ticket["digest"])

    def test_tampering_with_route_invalidates_authorization(self):
        self.sealed()
        ticket = dict(self.remote(), route="chart")
        with self.assertRaisesRegex(InputError, "does not match"):
            self.invoke("attach", window="shift", ticket=ticket)

    def test_resigned_wrong_reel_has_no_eligible_authorization(self):
        self.sealed()
        ticket = self.remote()
        data = {key: value for key, value in ticket.items() if key != "digest"}
        data["evidence"] = "0" * 64
        with self.assertRaisesRegex(InputError, "another sealed trace reel"):
            self.invoke(
                "attach", window="shift", ticket=dict(data, digest=fingerprint(data))
            )
        self.assertIsNone(self.invoke("release", window="shift")["authorization"])

    def test_authorization_dossier_public_sources_match_stored_evidence(self):
        ticket = self.chart()
        info = self.invoke("sources", window="shift")
        self.assertEqual(info["authorization"], ticket["digest"])
        self.assertEqual(
            info["sources"], {"roster_matches": True, "evidence_matches": True}
        )
        self.assertIn("cohort-count", info["carry"])
        self.assertNotIn("trace", info["carry"])

    def test_carry_uses_frozen_template_count_after_withdrawal(self):
        ticket = self.chart()
        self.withdraw("t00")
        report = self.invoke("carry", window="shift")
        self.assertEqual(report["route"], ticket["route"])
        self.assertEqual(report["minimum_traces"], ticket["minimum"])
        self.assertEqual(report["counts"]["narrow"], 2)
        self.assertEqual(
            len(self.invoke("eligible", window="shift", group="narrow")["eligible"]), 1
        )

    def test_scope_mismatched_authorization_cannot_be_transferred(self):
        self.sealed()
        ticket = self.remote()
        self.sealed("elsewhere")
        with self.assertRaisesRegex(InputError, "different roster"):
            self.invoke("attach", window="elsewhere", ticket=ticket)
        self.assertIsNone(self.invoke("release", window="elsewhere")["authorization"])
