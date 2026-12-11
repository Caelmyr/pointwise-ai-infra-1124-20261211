from collections import Counter
from itertools import pairwise


def describe(states, trajectories):
    occupancy = dict.fromkeys(states, 0)
    forward = tuple(zip(states, states[1:] + states[:1]))
    unordered = Counter()
    directed = Counter()
    steps = 0
    for trace in trajectories:
        for start, end in pairwise(trace):
            occupancy[start] += 1
            directed[start, end] += 1
            unordered[tuple(sorted((start, end)))] += 1
            steps += 1
    pairs = [
        {"states": list(pair), "count": count}
        for pair, count in sorted(unordered.items())
    ]
    legs = [
        {"from": start, "to": end, "count": count}
        for (start, end), count in sorted(directed.items())
    ]
    return {
        "occupancy": occupancy,
        "crossings": pairs,
        "directional_legs": legs,
        "legs": steps,
        "cycle": [list(pair) for pair in forward],
    }


def visit_alarm(roster, traces):
    census = describe(roster["states"], traces.values())
    alarm = max(census["occupancy"].values()) >= roster["occupancy_alarm"]
    return {"method": "occupancy-load", "state": "alarm" if alarm else "quiet"}


def per_site(roster, traces):
    by_site = {}
    for key, trace in traces.items():
        name = roster["marks"][key]["site"]
        by_site.setdefault(name, []).append(trace)
    return {
        site: describe(roster["states"], items)
        for site, items in sorted(by_site.items())
    }


def segments(roster, traces, count):
    """Audit the first and last observed legs without joining separate requests."""
    groups = {name: [] for name in ("leading", "trailing")}
    for motion in traces:
        if len(motion) > count:
            groups["leading"].append(motion[: count + 1])
            groups["trailing"].append(motion[-(count + 1) :])
        else:
            groups["leading"].append(motion)
            groups["trailing"].append(motion)
    return {
        part: describe(roster["states"], sequences)
        for part, sequences in groups.items()
    }


def transfer_matrix(states, trajectories):
    matrices = {left: dict.fromkeys(states, 0) for left in states}
    for trace in trajectories:
        for start, end in pairwise(trace):
            matrices[start][end] += 1
    return [
        {"from": start, "outbound": sum(cells.values()), "counts": cells}
        for start, cells in matrices.items()
    ]
