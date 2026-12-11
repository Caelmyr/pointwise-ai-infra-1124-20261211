"""Direction-aware three-state ring flow test.

The legacy workbench only looks at state occupancy and undirected crossings, so
two windows can share every marginal while their request trajectories circulate
in opposite coherence.  This module treats every sealed request trajectory as
one independent observation unit:

* each adjacent step gets ``+1`` / ``-1`` along the roster's ring order and
   ``0`` for a self-loop;
* a complete trajectory's original-direction net contribution is the sum of its
  step signs;
* the measured window statistic is the absolute whole-window net flow
  ``|sum(net_i)|`` taken in the recorded original direction;
* under the zero-bias reflection null every complete trace keeps its internal
  adjacency and may independently keep or reverse the whole trace, the two
  orientations being equiprobable.  Reversing a trace negates its net
  contribution.

The exact tail ``P(T* >= T_obs)`` is counted with a signed-sum dynamic
program so rosters up to the validated mark limit (128 traces) stay exact
without enumerating ``2**n`` assignments.
"""

from fractions import Fraction

METHOD = "trace-reflection"


def ring_sign(states, before, after):
    """Signed displacement of one adjacent step on the state ring.

    ``states`` is the roster's ordered ring (exactly three distinct states in
    this product).  A step one position forward in that order is ``+1``, one
    position backward is ``-1`` and staying in the same state contributes zero.
    """
    order = {state: index for index, state in enumerate(states)}
    ring = len(states)
    displacement = (order[after] - order[before]) % ring
    if displacement == 0:
        return 0
    return displacement if displacement <= ring // 2 else displacement - ring


def step_signs(states, sequence):
    return [ring_sign(states, before, after) for before, after in zip(sequence, sequence[1:])]


def trace_net(states, sequence):
    return sum(step_signs(states, sequence))


def judge_tail(tail, alpha):
    """Alarm when the exact tail is at or below the roster alpha threshold.

    Equality is an alarm by contract ("等于阈值也算告警").  ``alpha`` may be a
    ``Fraction`` or the roster's ``[numerator, denominator]`` pair.
    """
    if isinstance(alpha, (list, tuple)):
        alpha = Fraction(*alpha)
    return Fraction(tail) <= Fraction(alpha)


def orientation_support(weights):
    """Count whole-trace orientation assignments by absolute net flow.

    ``weights[i]`` is trace ``i``'s net contribution in its recorded direction.
    Each trace independently contributes either ``+w_i`` or ``-w_i``.  Zero
    weights still double the assignment count (two equiprobable orientations
    of the same net), so the total stays exactly ``2 ** len(weights)``.

    Returns ``{absolute_statistic: number_of_assignments}``.
    """
    signed = {0: 1}
    for weight in weights:
        following = {}
        for total, count in signed.items():
            for candidate in (total + weight, total - weight):
                following[candidate] = following.get(candidate, 0) + count
        signed = following
    support = {}
    for total, count in signed.items():
        absolute = abs(total)
        support[absolute] = support.get(absolute, 0) + count
    return dict(sorted(support.items()))


def observation_units(roster, traces):
    units = []
    for name in sorted(traces):
        sequence = list(traces[name])
        signs = step_signs(roster["states"], sequence)
        net = sum(signs)
        mark = roster["marks"].get(name, {})
        units.append(
            {
                "trace": name,
                "site": mark.get("site"),
                "length": len(sequence),
                "steps": len(signs),
                "step_signs": signs,
                "net": net,
                "orientation": "forward" if net > 0 else "reverse" if net < 0 else "balanced",
            }
        )
    return units


def reflection_analysis(roster, traces):
    """Full verifiable diagnosis for one sealed window."""
    units = observation_units(roster, traces)
    weights = [unit["net"] for unit in units]
    signed_net = sum(weights)
    observed = abs(signed_net)
    support = orientation_support(weights)
    orientations = 1 << len(weights)
    tail_hits = sum(count for statistic, count in support.items() if statistic >= observed)
    tail = Fraction(tail_hits, orientations)
    alpha = Fraction(*roster["alpha"])
    alarm = judge_tail(tail, alpha)
    decision = {
        "method": METHOD,
        "state": "alarm" if alarm else "quiet",
        "statistic": observed,
        "tail": f"{tail.numerator}/{tail.denominator}",
    }
    return {
        "window": roster["window"],
        "method": METHOD,
        "state": decision["state"],
        "decision": decision,
        "threshold": {
            "alpha": [alpha.numerator, alpha.denominator],
            "alpha_value": f"{alpha.numerator}/{alpha.denominator}",
            "rule": "exact tail <= alpha; equality alarms",
        },
        "observed": {
            "absolute_net_flow": observed,
            "signed_net_flow": signed_net,
            "direction": "original recorded order",
        },
        "null_model": {
            "name": "independent whole-trace reflection under zero bias",
            "observation_units": len(units),
            "orientations": orientations,
            "orientation_weight": "1/2 per trace orientation",
        },
        "tail": {
            "statistic_reached_or_exceeded": observed,
            "orientations_tail": tail_hits,
            "orientations_total": orientations,
            "exact": f"{tail.numerator}/{tail.denominator}",
            "unreduced": f"{tail_hits}/{orientations}",
        },
        "support": [
            {"absolute_net_flow": statistic, "orientations": count}
            for statistic, count in support.items()
        ],
        "units": units,
    }


def reflection_decision(roster, traces):
    """Estimator compatible with release tickets (method/state/statistic/tail)."""
    return reflection_analysis(roster, traces)["decision"]
