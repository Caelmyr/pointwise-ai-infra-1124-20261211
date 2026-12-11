from flowquilt.consent.withdrawals import (
    affected,
    exposure_notes,
    resolve,
    selection,
    transition_counts,
    withdrawn,
)
from flowquilt.roster.service import get_members
from flowquilt.validation import InputError, label, natural, object_with


class Consent:
    def __init__(self, reel):
        self.reel = reel

    def withdraw(self, body):
        object_with(body, ("window", "notice", "members", "reason"))
        window = label(body["window"], "window")
        with self.reel.open(window, write=True) as book:
            roster = book.need("roster")
            event = selection(body, roster)
            previous = book.get("withdrawal", event["notice"])
            if previous:
                if previous != event:
                    raise InputError(
                        "notice-conflict", "Withdrawal ID names a different instruction"
                    )
                return previous
            book.add("withdrawal", event["notice"], event)
            return event

    def overview(self, window):
        window = label(window, "window")
        with self.reel.open(window) as book:
            roster = book.need("roster")
            stopped = withdrawn(book)
            return {
                "window": window,
                "withdrawn": len(stopped),
                "active": len(roster["marks"]) - len(stopped),
                "affected_groups": affected(roster, stopped),
            }

    def eligible(self, window, group):
        group = label(group, "group")
        with self.reel.open(label(window, "window")) as book:
            members = get_members(book.need("roster"), group)
            active = resolve(book, members)
            return {"group": group, "eligible": active, "declared": len(members)}

    def notice(self, window, notice):
        with self.reel.open(label(window, "window")) as book:
            return book.need("withdrawal", label(notice, "notice"))

    def notices(self, window, limit=30):
        limit = natural(limit, "limit", 1, 100)
        with self.reel.open(label(window, "window")) as book:
            book.need("roster")
            records = book.rows("withdrawal", by_sequence=True)
        return {"window": window, "notices": records[-limit:], "count": len(records)}

    def timeline(self, window):
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            events = book.rows("withdrawal", by_sequence=True)
        return {"window": window, "changes": transition_counts(roster, events)}

    def footprint(self, window, trace):
        trace = label(trace, "trace")
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            if trace not in roster["marks"]:
                raise InputError(
                    "foreign-trace", "Trace does not belong to this roster", 404
                )
            records = book.rows("delivery", by_sequence=True)
            stopped = withdrawn(book)
        return dict(exposure_notes(records, trace, stopped), window=window)
