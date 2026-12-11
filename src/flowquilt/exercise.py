from math import ceil
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from flowquilt.current.service import describe
from flowquilt.worktop import Worktop


def declaration(window="regular", count=16, length=4, minimum=2):
    names = [f"t{i:02}" for i in range(count)]
    groups = {
        "full": names,
        "narrow": names[: min(2, count)],
        "alpha": names[:8],
        "beta": names[:4] + names[8:12],
        "gamma": [names[i] for i in (0, 1, 4, 5, 8, 9, 12, 13) if i < count],
    }
    return {
        "window": window,
        "states": ["A", "B", "C"],
        "marks": [
            {"trace": name, "length": length, "site": "east" if i % 2 else "west"}
            for i, name in enumerate(names)
        ],
        "cohorts": [
            {"group": group, "members": members}
            for group, members in groups.items()
            if members
        ],
        "alpha": [1, 20],
        "minimum": minimum,
        "occupancy_alarm": 30,
    }


def piece(trace, states, start=0):
    return {"trace": trace, "start": start, "states": list(states)}


def demo(worktop):
    window = "regular"
    worktop.invoke("declare", declaration(window))
    rows = [piece(f"t{i:02}", "ABCA" if i % 2 else "ACBA") for i in range(16)]
    worktop.invoke("spool", {"window": window, "bundle": "day", "pieces": rows})
    worktop.invoke("seal", {"window": window})
    ticket = worktop.invoke("issue", {"window": window})
    receipt = worktop.invoke(
        "deliver",
        {"window": window, "group": "full", "request": "morning", "route": "chart"},
    )
    return {
        "ticket": ticket,
        "receipt": receipt,
        "report": worktop.invoke("report", {"window": window}),
    }


def bench(size, rounds):
    material = [tuple("ABCA") if i % 2 else tuple("ACBA") for i in range(size)]
    measurements = []
    tracemalloc.start()
    try:
        for _ in range(rounds):
            started = perf_counter()
            summary = describe(["A", "B", "C"], material)
            measurements.append(perf_counter() - started)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    measurements.sort()
    return {
        "count": size,
        "rounds": rounds,
        "legs": summary["legs"],
        "peak_bytes": peak,
        "p95_ms": round(measurements[ceil(rounds * 0.95) - 1] * 1000, 3),
        "traces_per_second": round(size * rounds / sum(measurements), 1),
    }


def fuzz(seed, rounds):
    rng = Random(seed)
    for i in range(rounds):
        with TemporaryDirectory() as directory:
            paths = Path(directory)
            payload = [
                piece(f"t{j:02}", "".join(rng.choices("ABC", k=4))) for j in range(4)
            ]
            pieces = [
                piece(row["trace"], row["states"][start : start + 2], start)
                for row in payload
                for start in (0, 2)
            ]
            pieces.extend(pieces[:3])
            rng.shuffle(pieces)
            reports = []
            for index, rows in enumerate((payload, pieces)):
                worktop = Worktop(paths / str(index))
                worktop.invoke("declare", declaration(count=4))
                worktop.invoke(
                    "spool", {"window": "regular", "bundle": "bundle", "pieces": rows}
                )
                worktop.invoke("seal", {"window": "regular"})
                reports.append(worktop.invoke("report", {"window": "regular"}))
            if reports[0] != reports[1]:
                return {"seed": seed, "rounds": rounds, "mismatch": i}
    return {"seed": seed, "rounds": rounds, "mismatch": None}
