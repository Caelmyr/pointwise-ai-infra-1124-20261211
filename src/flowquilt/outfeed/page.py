from flowquilt.current.service import describe
from flowquilt.release.service import route_name
from flowquilt.validation import InputError, fingerprint, label, object_with, wire


def order(data):
    object_with(data, ("window", "group", "route", "request"))
    return {
        "window": label(data["window"], "window"),
        "group": label(data["group"], "group"),
        "request": label(data["request"], "request"),
        "route": route_name(data["route"]),
    }


def rendering(roster, seal, request, members):
    selected = seal["traces"]
    if not members:
        raise InputError("empty-output", "No eligible traces remain for delivery")
    if request["route"] == "vault":
        return {
            "clips": [
                {
                    "trace": name,
                    "states": selected[name],
                    "site": roster["marks"][name]["site"],
                }
                for name in members
            ]
        }
    summary = describe(roster["states"], (selected[name] for name in members))
    public_stats = {
        name: summary[name]
        for name in ("legs", "occupancy", "crossings", "directional_legs")
    }
    return {"traces": len(members), "aggregate": public_stats}


def delivery_cost(payload):
    """Pure, replay-stable measure of what an outlet actually handed over.

    Chart payloads carry only anonymous aggregates; vault payloads carry one
    clip per request trace.  The cost therefore makes the data-minimization
    difference between the two outlets visible on every receipt.
    """
    if "clips" in payload:
        clips = payload["clips"]
        return {
            "outlet": "vault",
            "observation_units": len(clips),
            "state_coordinates": sum(len(clip["states"]) for clip in clips),
            "payload_bytes": len(wire(payload)),
            "per_request_clips": True,
        }
    aggregate = payload["aggregate"]
    return {
        "outlet": "chart",
        "observation_units": payload["traces"],
        "state_coordinates": aggregate["legs"] + payload["traces"],
        "payload_bytes": len(wire(payload)),
        "per_request_clips": False,
    }


def ticket(request, authorization, payload):
    content = dict(request, authorization=authorization["digest"], contents=payload)
    return dict(
        content,
        cost=delivery_cost(payload),
        receipt=fingerprint(content),
    )


def legacy_guard(book, roster, members, request=None):
    return None


def format_page(window, route, data):
    totals = {"chart": 0, "vault": 0}
    for row in data:
        totals[row["receipt"]["route"]] += 1
    selected = [
        row["receipt"]
        for row in data
        if route is None or row["receipt"]["route"] == route
    ]
    return {"window": window, "counts": totals, "records": selected}


def index_by_group(receipts):
    ready = {}
    for row in receipts:
        name = row["group"]
        current = ready.setdefault(
            name, {"group": name, "chart": 0, "vault": 0, "latest": None}
        )
        current[row["route"]] += 1
        current["latest"] = row["request"]
    return sorted(ready.values(), key=lambda group: group["group"])
