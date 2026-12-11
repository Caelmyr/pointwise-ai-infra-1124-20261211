import json
import unittest
from fractions import Fraction
from pathlib import Path

from flowquilt.current.flow import (
    judge_tail,
    reflection_analysis,
    ring_sign,
)
from flowquilt.roster.spec import roster

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def load_window(name):
    envelope = json.loads((FIXTURES / f"{name}.json").read_text())
    value = roster(envelope["roster"])
    traces = {}
    for bundle in envelope["bundles"]:
        for piece in bundle["pieces"]:
            traces[piece["trace"]] = piece["states"]
    return value, traces


class TestRingSign(unittest.TestCase):
    def test_forward_and_backward_ring_steps(self):
        states = ["A", "B", "C"]
        self.assertEqual(ring_sign(states, "A", "B"), 1)
        self.assertEqual(ring_sign(states, "B", "C"), 1)
        self.assertEqual(ring_sign(states, "C", "A"), 1)
        self.assertEqual(ring_sign(states, "A", "C"), -1)
        self.assertEqual(ring_sign(states, "C", "B"), -1)
        self.assertEqual(ring_sign(states, "B", "A"), -1)
        self.assertEqual(ring_sign(states, "A", "A"), 0)

    def test_equality_threshold_is_an_alarm(self):
        self.assertTrue(judge_tail(Fraction(1, 20), [1, 20]))
        self.assertTrue(judge_tail(Fraction(1, 100), [1, 20]))
        self.assertFalse(judge_tail(Fraction(1, 10), [1, 20]))


class TestFixtureReflection(unittest.TestCase):
    def test_drift_is_coherent_alarm_with_exact_tail(self):
        value, traces = load_window("drift")
        analysis = reflection_analysis(value, traces)
        self.assertEqual(len(analysis["units"]), 16)
        self.assertTrue(all(unit["net"] == 3 for unit in analysis["units"]))
        self.assertEqual(analysis["observed"]["signed_net_flow"], 48)
        self.assertEqual(analysis["observed"]["absolute_net_flow"], 48)
        self.assertEqual(analysis["decision"], {
            "method": "trace-reflection",
            "state": "alarm",
            "statistic": 48,
            "tail": "1/32768",
        })
        tail = analysis["tail"]
        self.assertEqual((tail["orientations_tail"], tail["orientations_total"]), (2, 65536))
        self.assertEqual(tail["exact"], "1/32768")
        support = {row["absolute_net_flow"]: row["orientations"] for row in analysis["support"]}
        self.assertEqual(support[48], 2)
        self.assertEqual(sum(support.values()), 65536)
        self.assertTrue(analysis["state"] == "alarm")

    def test_quiet_is_balanced_and_quiet(self):
        value, traces = load_window("quiet")
        analysis = reflection_analysis(value, traces)
        nets = sorted(unit["net"] for unit in analysis["units"])
        self.assertEqual(nets.count(-3), 8)
        self.assertEqual(nets.count(3), 8)
        self.assertEqual(analysis["observed"]["signed_net_flow"], 0)
        self.assertEqual(analysis["observed"]["absolute_net_flow"], 0)
        self.assertEqual(analysis["decision"]["state"], "quiet")
        self.assertEqual(analysis["decision"]["tail"], "1/1")
        self.assertEqual(analysis["tail"]["orientations_tail"], 65536)

    def test_marginals_match_but_direction_judgement_differs(self):
        drift, drift_traces = load_window("drift")
        quiet, quiet_traces = load_window("quiet")
        from flowquilt.current.sweep import describe

        drift_census = describe(drift["states"], drift_traces.values())
        quiet_census = describe(quiet["states"], quiet_traces.values())
        self.assertEqual(drift_census["occupancy"], quiet_census["occupancy"])
        self.assertEqual(drift_census["crossings"], quiet_census["crossings"])
        self.assertNotEqual(
            drift_census["directional_legs"], quiet_census["directional_legs"]
        )
        self.assertEqual(
            reflection_analysis(drift, drift_traces)["state"], "alarm"
        )
        self.assertEqual(
            reflection_analysis(quiet, quiet_traces)["state"], "quiet"
        )

    def test_repacking_shuffling_and_duplicates_keep_analysis(self):
        envelope = json.loads((FIXTURES / "drift.json").read_text())
        value = roster(envelope["roster"])
        canonical = reflection_analysis(value, {
            piece["trace"]: piece["states"]
            for bundle in envelope["bundles"]
            for piece in bundle["pieces"]
        })
        # Split every trace into two shuffled, overlapping/duplicated pieces.
        pieces = []
        for bundle in envelope["bundles"]:
            for piece in bundle["pieces"]:
                states = piece["states"]
                pieces.append({
                    "trace": piece["trace"], "start": 0, "states": states[:2]
                })
                pieces.append({
                    "trace": piece["trace"], "start": 2, "states": states[2:]
                })
                pieces.append(dict(pieces[-1]))  # exact equal-value retransmit
        import random
        random.Random(7).shuffle(pieces)
        assembled = {}
        for piece in pieces:
            for offset, state in enumerate(piece["states"]):
                assembled.setdefault(piece["trace"], {})[piece["start"] + offset] = state
        traces = {name: [assembled[name][i] for i in range(4)] for name in sorted(assembled)}
        repacked = reflection_analysis(value, traces)
        self.assertEqual(repacked["decision"], canonical["decision"])
        self.assertEqual(repacked["support"], canonical["support"])
