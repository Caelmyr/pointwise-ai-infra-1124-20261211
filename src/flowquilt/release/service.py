from flowquilt.current.flow import reflection_analysis
from flowquilt.release.policy import POLICY, default_route
from flowquilt.release.ticket import (
    documented,
    make_ticket,
    projection,
    route_name,
    verify_ticket,
)
from flowquilt.validation import InputError, label, object_with


def standard_route(roster, report):
    """The original fixed chart chooser, retained for explicit injection."""
    return "chart"


class Releases:
    def __init__(self, reel, current, choose=default_route):
        self.reel = reel
        self.current = current
        self.choose = choose

    def issue(self, body):
        object_with(body, ("window",))
        window = label(body["window"], "window")
        with self.reel.open(window, write=True) as book:
            existing = book.get("release")
            if existing:
                return projection(existing)
            roster = book.need("roster")
            report = self.current.summary(book)
            current = make_ticket(roster, report, self.choose(roster, report))
            book.add("release", "only", current)
            return projection(current)

    def attach(self, body):
        object_with(body, ("window", "ticket"))
        with self.reel.open(label(body["window"], "window"), write=True) as book:
            ticket = verify_ticket(
                book.need("roster"), book.need("seal"), body["ticket"]
            )
            existing = book.get("release")
            if existing and existing != ticket:
                raise InputError(
                    "release-occupied", "Only one route can consume this sealed reel"
                )
            if existing is None:
                book.add("release", "only", ticket)
            return projection(ticket)

    def inspect(self, window):
        with self.reel.open(label(window, "window")) as book:
            book.need("roster")
            result = book.get("release")
            return {
                "window": window,
                "authorization": projection(result) if result else None,
            }

    def choices(self, window):
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            sealed = book.get("seal")
            available = book.get("release")
            diagnosis = None
            policy_route = None
            if sealed is not None:
                analysis = reflection_analysis(roster, sealed["traces"])
                diagnosis = analysis["decision"]
                policy_route = default_route(roster, {"decision": diagnosis})
        return {
            "window": window,
            "sealed": sealed is not None,
            "route": available["route"] if available else None,
            "groups": sorted(roster["cohorts"]),
            "minimum": roster["minimum"],
            "diagnosis": diagnosis,
            "default_policy": POLICY["name"],
            "policy_route": policy_route,
            "policy_reason": POLICY["reason"],
        }

    def inspect_sources(self, window):
        with self.reel.open(label(window, "window")) as book:
            ticket = book.need("release")
            return documented(ticket, book.need("roster"), book.get("seal"))

    def carry(self, window):
        with self.reel.open(label(window, "window")) as book:
            ticket = book.need("release")
            roster = book.need("roster")
        return {
            "window": window,
            "route": ticket["route"],
            "counts": {
                key: len(items) for key, items in sorted(roster["cohorts"].items())
            },
            "minimum_traces": ticket["minimum"],
        }


def must_match(book, route):
    release = book.need("release")
    if release["route"] != route:
        raise InputError(
            "release-route", "This authorization is assigned to the other outlet"
        )
    return release
