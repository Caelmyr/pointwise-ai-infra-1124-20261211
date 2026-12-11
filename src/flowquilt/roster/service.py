from collections import Counter

from flowquilt.roster.spec import roster
from flowquilt.validation import InputError, fingerprint, label, natural


class Rosters:
    def __init__(self, reel):
        self.reel = reel

    def declare(self, body):
        value = roster(body)
        with self.reel.open(value["window"], write=True) as book:
            previous = book.get("roster")
            if previous is not None and previous != value:
                raise InputError("roster-frozen", "Window has a different roster")
            if previous is None:
                book.add("roster", "only", value)
        return overview(value)

    def info(self, window):
        with self.reel.open(label(window, "window")) as book:
            return overview(book.need("roster"))

    def cohort(self, window, group):
        with self.reel.open(label(window, "window")) as book:
            members = get_members(book.need("roster"), label(group, "group"))
            return {"group": group, "members": members, "count": len(members)}

    def timing(self, window):
        with self.reel.open(label(window, "window")) as book:
            value = book.need("roster")
            by_site = Counter(mark["site"] for mark in value["marks"].values())
            lengths = Counter(mark["length"] for mark in value["marks"].values())
            return {
                "window": window,
                "by_site": dict(by_site),
                "by_length": [
                    {"length": length, "traces": count}
                    for length, count in sorted(lengths.items())
                ],
                "steps": sum(length * count for length, count in lengths.items()),
            }

    def marks(self, window, site=None, limit=20, after=None):
        limit = natural(limit, "limit", 1, 128)
        if site is not None:
            label(site, "site")
        if after is not None:
            label(after, "after trace")
        with self.reel.open(label(window, "window")) as book:
            value = book.need("roster")
            marks = [
                mark
                for key, mark in sorted(value["marks"].items())
                if (site is None or mark["site"] == site)
                and (after is None or key > after)
            ]
            page = marks[:limit]
            return {
                "window": window,
                "marks": page,
                "more": len(marks) > limit,
                "next": page[-1]["trace"] if page else after,
            }


def overview(value):
    return {
        "window": value["window"],
        "states": value["states"],
        "traces": len(value["marks"]),
        "cohorts": {group: len(members) for group, members in value["cohorts"].items()},
        "stamp": fingerprint(value),
        "minimum": value["minimum"],
    }


def get_members(roster, group):
    try:
        return roster["cohorts"][group]
    except KeyError:
        raise InputError(
            "unknown-group", "Cohort does not belong to this window", 404
        ) from None
