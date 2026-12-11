from flowquilt.validation import InputError, fingerprint, label, object_with, sequence


def selection(body, roster):
    object_with(body, ("window", "notice", "members", "reason"))
    members = [
        label(trace, "trace") for trace in sequence(body["members"], "members", 128)
    ]
    if (
        not members
        or len(members) != len(set(members))
        or set(members) - roster["marks"].keys()
    ):
        raise InputError(
            "withdraw-members", "Withdraw distinct traces from the same roster", 400
        )
    reason = body["reason"]
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 200:
        raise InputError(
            "withdraw-reason", "A bounded nonempty reason is required", 400
        )
    fields = {
        "notice": label(body["notice"], "notice"),
        "members": sorted(members),
        "reason": reason.strip(),
        "window": roster["window"],
    }
    return dict(fields, stamp=fingerprint(fields))


def withdrawn(book):
    return {name for notice in book.rows("withdrawal") for name in notice["members"]}


def resolve(book, names):
    stopped = withdrawn(book)
    return [name for name in names if name not in stopped]


def affected(roster, stopped):
    return [
        {
            "group": label,
            "eligible": len(set(names) - stopped),
            "removed": len(set(names) & stopped),
        }
        for label, names in sorted(roster["cohorts"].items())
    ]


def transition_counts(roster, events):
    """Count actual removals at each notice once, even after overlapping requests."""
    previous = set()
    history = []
    for item in events:
        members = set(item["members"])
        first_time = members - previous
        previous.update(members)
        history.append(
            {
                "notice": item["notice"],
                "newly_removed": len(first_time),
                "previously_removed": len(members) - len(first_time),
                "remaining": len(roster["marks"]) - len(previous),
                "affected": [
                    key
                    for key, cohort in sorted(roster["cohorts"].items())
                    if first_time.intersection(cohort)
                ],
            }
        )
    return history


def exposure_notes(records, trace, stopped):
    actual = [item["receipt"] for item in records if trace in item["members"]]
    return {
        "trace": trace,
        "eligible": trace not in stopped,
        "prior_charts": sum(row["route"] == "chart" for row in actual),
        "prior_clips": sum(row["route"] == "vault" for row in actual),
        "requests": [row["request"] for row in actual],
    }
