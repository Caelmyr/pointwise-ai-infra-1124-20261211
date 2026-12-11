from fractions import Fraction

from flowquilt.validation import InputError, label, natural, object_with, sequence


def roster(data):
    object_with(
        data,
        ("window", "states", "marks", "cohorts", "alpha", "minimum", "occupancy_alarm"),
    )
    states = [label(item, "state") for item in sequence(data["states"], "states", 3)]
    if len(set(states)) != 3:
        raise InputError(
            "states", "Three different states in forward order are required", 400
        )
    marks = {}
    for item in sequence(data["marks"], "marks", 128):
        object_with(item, ("trace", "length", "site"))
        key = label(item["trace"], "trace")
        mark = {
            "trace": key,
            "length": natural(item["length"], "length", 2, 128),
            "site": label(item["site"], "site"),
        }
        if key in marks:
            raise InputError(
                "roster-identity", "A trace appears twice in the roster", 400
            )
        marks[key] = mark
    if not marks:
        raise InputError("roster-empty", "At least one trace must be declared", 400)
    cohorts = catalogs(data["cohorts"], marks)
    value = sequence(data["alpha"], "alpha", 2)
    if len(value) != 2:
        raise InputError("threshold", "Alpha requires numerator and denominator", 400)
    n, d = (natural(item, "alpha", 1, 10**6) for item in value)
    alpha = Fraction(n, d)
    if alpha > 1:
        raise InputError("threshold", "Alpha cannot exceed one", 400)
    return {
        "window": label(data["window"], "window"),
        "states": states,
        "marks": marks,
        "cohorts": cohorts,
        "alpha": [alpha.numerator, alpha.denominator],
        "minimum": natural(data["minimum"], "minimum", 2, 128),
        "occupancy_alarm": natural(
            data["occupancy_alarm"], "occupancy alarm", 1, 16384
        ),
    }


def catalogs(items, marks):
    result = {}
    for item in sequence(items, "cohorts", 32):
        object_with(item, ("group", "members"))
        group = label(item["group"], "group")
        members = [
            label(key, "trace") for key in sequence(item["members"], "members", 128)
        ]
        if (
            not members
            or len(set(members)) != len(members)
            or set(members) - marks.keys()
        ):
            raise InputError(
                "groups", "Cohort must have distinct traces in the roster", 400
            )
        if group in result:
            raise InputError("groups", "Cohort name is duplicated", 400)
        result[group] = sorted(members)
    if not result:
        raise InputError("groups", "At least one cohort must be declared", 400)
    return result
