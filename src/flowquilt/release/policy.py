"""Program-decided outlet policy for a sealed window.

A sealed window may authorize exactly one outlet.  The default policy is driven
by the directional reflection diagnosis:

* ``alarm`` (a statistically coherent same-direction reflux) defaults to the
  isolated ``vault`` library, because investigating reflux needs the
  per-request trace clips; the anonymous operations chart remains reachable
  through a separately imported, correctly authorized chart artifact.
* ``quiet`` (balanced orientations, as in the normal shift) defaults to the
  anonymous ``chart`` outlet for the operations kanban.

The decision is deterministic and purely a function of the roster threshold and
the sealed trajectories' diagnosis; callers may inject another chooser.
"""

POLICY = {
    "name": "directional-reflection-default",
    "alarm": "vault",
    "quiet": "chart",
    "reason": (
        "An alarm on same-direction ring flow needs per-request clips in the "
        "isolated library; a quiet window follows the ordinary anonymous chart "
        "shift delivery."
    ),
}


def default_route(roster, report):
    decision = report.get("decision") or {}
    state = decision.get("state", "quiet")
    return POLICY[state] if state in POLICY else "chart"


def policy_for_decision(state):
    return POLICY.get(state, "chart")
