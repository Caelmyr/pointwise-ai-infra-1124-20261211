from flowquilt.current.flow import reflection_analysis, reflection_decision
from flowquilt.current.sweep import (
    describe,
    per_site,
    segments,
    transfer_matrix,
    visit_alarm,
)
from flowquilt.roster.service import get_members
from flowquilt.validation import InputError, label, natural


class Current:
    def __init__(self, reel, estimator=reflection_decision):
        self.reel = reel
        self.estimator = estimator

    def summary(self, book):
        roster = book.need("roster")
        seal = book.get("seal")
        if seal is None:
            raise InputError(
                "not-sealed",
                "Seal the complete trajectories before requesting a report",
            )
        traces = seal["traces"]
        observations = describe(roster["states"], traces.values())
        analysis = reflection_analysis(roster, traces)
        return dict(
            observations,
            window=roster["window"],
            evidence=seal["digest"],
            traces=len(traces),
            decision=self.estimator(roster, traces),
            flow=analysis,
        )

    def flow(self, window):
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            seal = book.need("seal")
            return reflection_analysis(roster, seal["traces"])

    def report(self, window):
        with self.reel.open(label(window, "window")) as book:
            return self.summary(book)

    def spread(self, window):
        with self.reel.open(label(window, "window")) as book:
            region = book.need("roster")
            sealed = book.need("seal")
        sites = per_site(region, sealed["traces"])
        return {"window": window, "evidence": sealed["digest"], "sites": sites}

    def recount(self, window, group):
        group = label(group, "group")
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            seal = book.need("seal")
            members = get_members(roster, group)
            traces = [seal["traces"][trace] for trace in members]
        return dict(
            describe(roster["states"], traces),
            group=group,
            traces=len(traces),
            evidence=seal["digest"],
        )

    def compare(self, first, second):
        one, two = self.report(first), self.report(second)
        return {
            "first": first,
            "second": second,
            "equal_occupancy": one["occupancy"] == two["occupancy"],
            "equal_crossings": one["crossings"] == two["crossings"],
            "decisions": [one["decision"], two["decision"]],
        }

    def slices(self, window, count=2, group=None):
        count = natural(count, "count", 1, 127)
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            sealed = book.need("seal")
        sources = sealed["traces"]
        keys = (
            get_members(roster, label(group, "group"))
            if group is not None
            else sorted(sources)
        )
        views = segments(roster, (sources[key] for key in keys), count)
        return {
            "window": window,
            "evidence": sealed["digest"],
            "trace_count": len(keys),
            "max_legs": count,
            "views": views,
        }

    def matrix(self, window):
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            sealed = book.need("seal")
        items = transfer_matrix(roster["states"], sealed["traces"].values())
        return {"window": window, "evidence": sealed["digest"], "rows": items}
