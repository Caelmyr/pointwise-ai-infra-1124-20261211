from collections import defaultdict

from flowquilt.validation import InputError, label, natural, object_with, sequence


def collect_pieces(data, roster):
    evidence = {}
    for row in sequence(data, "pieces"):
        object_with(row, ("trace", "start", "states"))
        trace = label(row["trace"], "trace")
        mark = roster["marks"].get(trace)
        if mark is None:
            raise InputError(
                "foreign-trace", "Trace is outside the declared window", 400
            )
        first = natural(row["start"], "start", 0, mark["length"] - 1)
        states = sequence(row["states"], "states", mark["length"] - first)
        if not states:
            raise InputError(
                "empty-piece", "A piece must carry at least one state", 400
            )
        for index, state in enumerate(states, first):
            if state not in roster["states"]:
                raise InputError(
                    "unknown-state", "A state is outside the roster alphabet", 400
                )
            key = (trace, index)
            if key in evidence and evidence[key]["state"] != state:
                raise InputError(
                    "coordinate-conflict",
                    "Two pieces give different states at a coordinate",
                )
            evidence[key] = {"trace": trace, "index": index, "state": state}
    return [row for _, row in sorted(evidence.items())]


def coordinates(rows):
    states = defaultdict(dict)
    for row in rows:
        states[row["trace"]][row["index"]] = row["state"]
    return states


def group_runs(indices):
    groups = []
    for index in indices:
        if groups and groups[-1][1] == index:
            groups[-1][1] += 1
        else:
            groups.append([index, index + 1])
    return groups


def assemble(roster, rows):
    by_trace = coordinates(rows)
    complete, missing = {}, {}
    for trace, mark in roster["marks"].items():
        states = by_trace[trace]
        gaps = [i for i in range(mark["length"]) if i not in states]
        if gaps:
            missing[trace] = group_runs(gaps)
        else:
            complete[trace] = [states[i] for i in range(mark["length"])]
    return complete, missing
