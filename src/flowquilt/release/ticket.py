from flowquilt.validation import (
    InputError,
    checked_stamp,
    fingerprint,
    label,
    natural,
    object_with,
)

FIELDS = ("window", "roster", "evidence", "route", "decision", "minimum")


def route_name(route):
    if route not in ("chart", "vault"):
        raise InputError("route", "Route must be chart or vault", 400)
    return route


def make_ticket(roster, report, route):
    body = {
        "window": roster["window"],
        "roster": fingerprint(roster),
        "evidence": report["evidence"],
        "route": route_name(route),
        "decision": report["decision"],
        "minimum": roster["minimum"],
    }
    return dict(body, digest=fingerprint(body))


def verify_ticket(roster, seal, body):
    object_with(body, (*FIELDS, "digest"))
    plain = {key: body[key] for key in FIELDS}
    checked_stamp(body["digest"], "ticket")
    if fingerprint(plain) != body["digest"]:
        raise InputError(
            "ticket-digest", "Authorization digest does not match the attached ticket"
        )
    if body["window"] != roster["window"] or body["roster"] != fingerprint(roster):
        raise InputError(
            "ticket-scope", "Authorization was issued for a different roster"
        )
    if body["evidence"] != seal["digest"]:
        raise InputError(
            "ticket-evidence", "Authorization refers to another sealed trace reel"
        )
    route_name(body["route"])
    minimum = natural(body["minimum"], "minimum", 2, 128)
    if minimum != roster["minimum"]:
        raise InputError(
            "ticket-minimum", "Authorization has another audience contract"
        )
    decision = object_with(
        body["decision"], ("method", "state"), ("statistic", "tail", "scores")
    )
    label(decision["method"], "method")
    if decision["state"] not in ("alarm", "quiet"):
        raise InputError("ticket-decision", "Unrecognized review state", 400)
    return body


def projection(value):
    return {name: item for name, item in value.items() if name != "decision"}


def documented(ticket, roster, seal):
    return {
        "window": ticket["window"],
        "authorization": ticket["digest"],
        "route": ticket["route"],
        "sources": {
            "roster_matches": ticket["roster"] == fingerprint(roster),
            "evidence_matches": seal is not None
            and seal["digest"] == ticket["evidence"],
        },
        "carry": {
            "chart": ["cohort-count", "state-occupancy", "state-crossings"],
            "vault": ["trace", "site", "states"],
        }[ticket["route"]],
    }
