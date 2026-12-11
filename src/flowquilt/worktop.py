from flowquilt.consent.service import Consent
from flowquilt.current.service import Current
from flowquilt.outfeed.service import Outfeed
from flowquilt.reel.logbook import Reel
from flowquilt.release.service import Releases
from flowquilt.roster.service import Rosters
from flowquilt.traces.service import Traces
from flowquilt.validation import InputError, object_with

COMMANDS = {
    "declare": ("rosters", "declare"),
    "spool": ("traces", "spool"),
    "seal": ("traces", "seal"),
    "issue": ("releases", "issue"),
    "attach": ("releases", "attach"),
    "withdraw": ("consent", "withdraw"),
    "deliver": ("outfeed", "deliver"),
}
VIEWS = {
    "matrix": ("current", "matrix", ("window",), ()),
    "slices": ("current", "slices", ("window",), ("count", "group")),
    "sources": ("releases", "inspect_sources", ("window",), ()),
    "carry": ("releases", "carry", ("window",), ()),
    "withdrawal-timeline": ("consent", "timeline", ("window",), ()),
    "footprint": ("consent", "footprint", ("window", "trace"), ()),
    "outfeed-ledger": ("outfeed", "ledger", ("window",), ()),
    "receipt-check": ("outfeed", "check", ("window", "request"), ()),
    "register": ("reel", "register", ("window",), ()),
    "locate": ("reel", "locate", ("window", "action", "identity"), ()),
    "roster": ("rosters", "info", ("window",), ()),
    "timing": ("rosters", "timing", ("window",), ()),
    "cohort": ("rosters", "cohort", ("window", "group"), ()),
    "marks": ("rosters", "marks", ("window",), ("site", "limit", "after")),
    "bundle": ("traces", "bundle", ("window", "bundle"), ()),
    "gaps": ("traces", "gaps", ("window",), ()),
    "stripe": ("traces", "stripe", ("window", "trace"), ()),
    "report": ("current", "report", ("window",), ()),
    "flow": ("current", "flow", ("window",), ()),
    "recount": ("current", "recount", ("window", "group"), ()),
    "compare": ("current", "compare", ("first", "second"), ()),
    "spread": ("current", "spread", ("window",), ()),
    "release": ("releases", "inspect", ("window",), ()),
    "outlets": ("releases", "choices", ("window",), ()),
    "consent": ("consent", "overview", ("window",), ()),
    "eligible": ("consent", "eligible", ("window", "group"), ()),
    "notice": ("consent", "notice", ("window", "notice"), ()),
    "notices": ("consent", "notices", ("window",), ("limit",)),
    "pages": ("outfeed", "pages", ("window",), ("route", "limit")),
    "ready": ("outfeed", "ready", ("window", "group", "route"), ()),
    "receipt": ("reel", "recall", ("window", "request"), ()),
    "journal": ("reel", "history", ("window",), ("after", "limit")),
    "count": ("reel", "count", ("window",), ()),
}


def values(action, params):
    result = dict(params)
    for key in result:
        if key in ("limit", "count") or (key == "after" and action == "journal"):
            if len(result[key]) > 10:
                raise InputError("query", f"Invalid {key}", 400)
            try:
                result[key] = int(result[key])
            except ValueError:
                raise InputError("query", f"Invalid {key}", 400) from None
    return result


class Worktop:
    def __init__(self, directory, *, estimator=None, chooser=None, guard=None):
        reel = Reel(directory)
        self.reel = reel
        self.rosters = Rosters(reel)
        self.traces = Traces(reel)
        self.current = Current(
            reel, **({"estimator": estimator} if estimator is not None else {})
        )
        self.releases = Releases(
            reel, self.current, **({"choose": chooser} if chooser is not None else {})
        )
        self.outfeed = Outfeed(reel, **({"guard": guard} if guard is not None else {}))
        self.consent = Consent(reel)

    def invoke(self, operation, data):
        if operation in COMMANDS:
            component, method = COMMANDS[operation]
            return getattr(getattr(self, component), method)(data)
        if operation in VIEWS:
            component, method, required, extra = VIEWS[operation]
            object_with(data, required, extra)
            return getattr(getattr(self, component), method)(**data)
        raise InputError("operation", "Unknown operation", 404)
