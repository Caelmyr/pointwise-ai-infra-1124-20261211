import json
import shutil
import tempfile
import unittest
from pathlib import Path

from flowquilt.validation import InputError
from flowquilt.worktop import Worktop

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text())


def build_drift_ledger(home):
    """Declare, spool, seal and install the compliant imported chart ticket."""
    home = Path(home)
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True, exist_ok=True)
    worktop = Worktop(home)
    envelope = fixture("drift.json")
    worktop.invoke("declare", envelope["roster"])
    for bundle in envelope["bundles"]:
        worktop.invoke("spool", bundle)
    sealed = worktop.invoke("seal", {"window": "drift"})
    attached = worktop.invoke("attach", fixture("remote-chart.json"))
    assert attached["route"] == "chart"
    return worktop, sealed, attached


def deliver_chart(worktop, group, request):
    return worktop.invoke(
        "deliver",
        {"window": "drift", "group": group, "route": "chart", "request": request},
    )


class TestNarrowSingleTraceRejection(unittest.TestCase):
    def test_withdrawing_one_narrow_member_rejects_single_trace_chart(self):
        with tempfile.TemporaryDirectory() as home:
            worktop, _, _ = build_drift_ledger(home)
            worktop.invoke("withdraw", fixture("withdraw-one.json"))

            with self.assertRaises(InputError) as caught:
                deliver_chart(worktop, "narrow", "narrow-after-one")
            self.assertEqual(caught.exception.code, "chart-minimum")
            self.assertEqual(caught.exception.status, 409)

            # No receipt or delivery index entry may survive a rejection.
            pages = worktop.invoke("pages", {"window": "drift"})
            self.assertEqual(pages["counts"], {"chart": 0, "vault": 0})
            with self.assertRaises(InputError) as missing:
                worktop.invoke("receipt", {"window": "drift", "request": "narrow-after-one"})
            self.assertEqual(missing.exception.status, 404)
            self.assertEqual(
                worktop.invoke("outfeed-ledger", {"window": "drift"})["delivered"], 0
            )

            # A suitable multi-trace chart still actually delivers.
            receipt = deliver_chart(worktop, "alpha", "alpha-multi")
            self.assertEqual(receipt["contents"]["traces"], 7)  # alpha lost t00
            self.assertEqual(receipt["cost"]["observation_units"], 7)
            self.assertEqual(receipt["cost"]["outlet"], "chart")
            self.assertNotIn("t00", json.dumps(receipt["contents"]))
            self.assertEqual(
                worktop.invoke("outfeed-ledger", {"window": "drift"})["delivered"], 1
            )


class TestMultiChartProtectionContract(unittest.TestCase):
    def run_ledger(self, withdrawal_file):
        with tempfile.TemporaryDirectory() as home:
            worktop, _, _ = build_drift_ledger(home)
            alpha = deliver_chart(worktop, "alpha", "alpha-1")
            beta = deliver_chart(worktop, "beta", "beta-1")
            worktop.invoke("withdraw", fixture(withdrawal_file))

            rejected = None
            gamma = None
            try:
                gamma = deliver_chart(worktop, "gamma", "gamma-1")
            except InputError as error:
                rejected = error

            # Reopen the ledger in a fresh worktop (new process equivalent).
            reopened = Worktop(Path(home))
            replayed_alpha = reopened.invoke(
                "receipt", {"window": "drift", "request": "alpha-1"}
            )
            check = reopened.invoke(
                "receipt-check", {"window": "drift", "request": "alpha-1"}
            )
            ledger = reopened.invoke("outfeed-ledger", {"window": "drift"})
            yield {
                "alpha": alpha,
                "beta": beta,
                "gamma": gamma,
                "rejected": rejected,
                "replayed_alpha": replayed_alpha,
                "check": check,
                "ledger": ledger,
                "home": home,
                "reopened": reopened,
            }

    def test_withdraw_one_breaks_contract_for_gamma(self):
        for state in self.run_ledger("withdraw-one.json"):
            self.assertIsNotNone(state["rejected"])
            self.assertEqual(state["rejected"].code, "chart-contract")
            self.assertIn("['alpha', 'beta', 'gamma']", str(state["rejected"]))
            self.assertIn("['t01']", str(state["rejected"]))
            self.assertIsNone(state["gamma"])
            self.assertEqual(state["ledger"]["delivered"], 2)
            self.assertEqual(
                [group["group"] for group in state["ledger"]["groups"]],
                ["alpha", "beta"],
            )
            self.assertEqual(state["replayed_alpha"], state["alpha"])
            self.assertTrue(state["check"]["matches_frozen_release"])
            with self.assertRaises(InputError):
                state["reopened"].invoke(
                    "receipt", {"window": "drift", "request": "gamma-1"}
                )
            # The withdrawal itself and the template are untouched.
            consent = state["reopened"].invoke("consent", {"window": "drift"})
            self.assertEqual(consent["withdrawn"], 1)
            self.assertEqual(
                state["reopened"].invoke("cohort", {"window": "drift", "group": "gamma"})["members"],
                fixture("drift.json")["roster"]["cohorts"][4]["members"],
            )

    def test_withdraw_pair_satisfies_contract_and_gamma_delivers(self):
        for state in self.run_ledger("withdraw-pair.json"):
            self.assertIsNone(state["rejected"])
            self.assertEqual(state["gamma"]["contents"]["traces"], 6)
            self.assertEqual(state["gamma"]["cost"]["observation_units"], 6)
            self.assertEqual(state["ledger"]["delivered"], 3)
            groups = {group["group"]: group for group in state["ledger"]["groups"]}
            self.assertEqual(groups["gamma"]["chart"], 1)
            self.assertEqual(state["replayed_alpha"], state["alpha"])
            self.assertTrue(state["check"]["matches_frozen_release"])
            gamma_receipt = state["reopened"].invoke(
                "receipt", {"window": "drift", "request": "gamma-1"}
            )
            self.assertEqual(gamma_receipt, state["gamma"])
            consent = state["reopened"].invoke("consent", {"window": "drift"})
            self.assertEqual(consent["withdrawn"], 2)


class TestOutletPolicyAndIsolation(unittest.TestCase):
    def test_alarm_defaults_to_vault_and_chart_entry_cannot_read_clips(self):
        with tempfile.TemporaryDirectory() as home:
            worktop = Worktop(Path(home))
            envelope = fixture("drift.json")
            worktop.invoke("declare", envelope["roster"])
            for bundle in envelope["bundles"]:
                worktop.invoke("spool", bundle)
            worktop.invoke("seal", {"window": "drift"})
            outlets = worktop.invoke("outlets", {"window": "drift"})
            self.assertEqual(outlets["diagnosis"]["state"], "alarm")
            self.assertEqual(outlets["policy_route"], "vault")
            ticket = worktop.invoke("issue", {"window": "drift"})
            self.assertEqual(ticket["route"], "vault")

            receipt = worktop.invoke(
                "deliver",
                {"window": "drift", "group": "full", "route": "vault", "request": "clips-1"},
            )
            self.assertEqual(len(receipt["contents"]["clips"]), 16)
            self.assertEqual(receipt["cost"]["outlet"], "vault")
            self.assertEqual(receipt["cost"]["observation_units"], 16)
            self.assertTrue(all("states" in clip and "trace" in clip for clip in receipt["contents"]["clips"]))

            # The chart outlet is not authorized on this sealed window.
            with self.assertRaises(InputError) as blocked:
                worktop.invoke(
                    "deliver",
                    {"window": "drift", "group": "full", "route": "chart", "request": "chart-attempt"},
                )
            self.assertIn("other outlet", str(blocked.exception))
            self.assertEqual(
                worktop.invoke("outfeed-ledger", {"window": "drift"})["delivered"], 1
            )

    def test_quiet_defaults_to_chart_and_keeps_normal_shift_chain(self):
        with tempfile.TemporaryDirectory() as home:
            worktop = Worktop(Path(home))
            envelope = fixture("quiet.json")
            worktop.invoke("declare", envelope["roster"])
            for bundle in envelope["bundles"]:
                worktop.invoke("spool", bundle)
            worktop.invoke("seal", {"window": "quiet"})
            outlets = worktop.invoke("outlets", {"window": "quiet"})
            self.assertEqual(outlets["diagnosis"], {
                "method": "trace-reflection",
                "state": "quiet",
                "statistic": 0,
                "tail": "1/1",
            })
            self.assertEqual(outlets["policy_route"], "chart")
            ticket = worktop.invoke("issue", {"window": "quiet"})
            self.assertEqual(ticket["route"], "chart")
            receipt = worktop.invoke(
                "deliver",
                {"window": "quiet", "group": "full", "route": "chart", "request": "normal-morning"},
            )
            self.assertEqual(receipt["contents"]["traces"], 16)
            self.assertEqual(set(receipt["contents"]), {"traces", "aggregate"})
