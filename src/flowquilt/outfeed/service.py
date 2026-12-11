from flowquilt.consent.service import resolve
from flowquilt.outfeed.contract import chart_guard
from flowquilt.outfeed.page import (
    format_page,
    index_by_group,
    order,
    rendering,
    ticket,
)
from flowquilt.release.service import must_match, route_name
from flowquilt.roster.service import get_members
from flowquilt.validation import InputError, label, natural


class Outfeed:
    def __init__(self, reel, guard=chart_guard):
        self.reel = reel
        self.guard = guard

    def deliver(self, body):
        request = order(body)
        with self.reel.open(request["window"], write=True) as book:
            previous = book.get("delivery", request["request"])
            if previous:
                if previous["order"] != request:
                    raise InputError(
                        "delivery-conflict",
                        "This request already names another delivery",
                    )
                return previous["receipt"]
            roster, release, members, seal = inputs(book, request)
            if request["route"] == "chart":
                self.guard(book, roster, members, request)
            visible = rendering(roster, seal, request, members)
            receipt = ticket(request, release, visible)
            book.add(
                "delivery",
                request["request"],
                {"order": request, "receipt": receipt, "members": members},
            )
            return receipt

    def pages(self, window, route=None, limit=30):
        limit = natural(limit, "limit", 1, 100)
        if route is not None:
            route_name(route)
        with self.reel.open(label(window, "window")) as book:
            book.need("roster")
            data = book.rows("delivery", by_sequence=True)
        page = format_page(window, route, data)
        page["records"] = page["records"][-limit:]
        return page

    def ready(self, window, group, route):
        request = order(
            {"window": window, "group": group, "route": route, "request": "preview"}
        )
        guard_report = None
        with self.reel.open(request["window"]) as book:
            roster, release, members, seal = inputs(book, request)
            if route == "chart":
                guard_report = self.guard(book, roster, members, request)
            preview = rendering(roster, seal, request, members)
        count = preview["traces"] if route == "chart" else len(preview["clips"])
        return {
            "window": window,
            "group": group,
            "route": route,
            "count": count,
            "authorization": release["digest"],
            "guard": guard_report,
        }

    def ledger(self, window):
        with self.reel.open(label(window, "window")) as book:
            book.need("roster")
            receipts = [
                row["receipt"] for row in book.rows("delivery", by_sequence=True)
            ]
        return {
            "window": window,
            "delivered": len(receipts),
            "groups": index_by_group(receipts),
        }

    def check(self, window, request):
        window = label(window, "window")
        with self.reel.open(window) as book:
            record = book.need("delivery", label(request, "request"))
            release = book.need("release")
        old = record["receipt"]
        replay = ticket(record["order"], release, old["contents"])
        return {
            "window": window,
            "request": request,
            "receipt": old["receipt"],
            "matches_frozen_release": replay == old,
        }


def inputs(book, request):
    roster = book.need("roster")
    release = must_match(book, request["route"])
    seal = book.need("seal")
    members = resolve(book, get_members(roster, request["group"]))
    return roster, release, members, seal
