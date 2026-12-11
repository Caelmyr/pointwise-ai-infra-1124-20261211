"""Chart delivery guards.

Every operations chart may only use complete, still-qualified traces from the
requested template and must clear the roster's minimum group size.  On top of
that the window carries an explicit cross-chart protection contract: once charts
have actually been delivered, group every trace that contributed to at least one
chart by the set of chart bands (cohort names) it participated in, counting the
chart currently being prepared with its *current* eligible contributors.  Every
non-empty participation bucket must itself hold at least the roster minimum.

Historical receipts keep their original contributor attribution even after a
member withdraws; withdrawals only change the contribution set of future
charts.  A rejected chart writes no delivery row and leaves no receipt.
"""

from flowquilt.validation import InputError


def chart_contributions(book):
    """``{band: {trace, ...}}`` from successful chart delivery records."""
    bands = {}
    for row in book.rows("delivery", by_sequence=True):
        order = row.get("order") or {}
        if order.get("route") != "chart":
            continue
        band = order.get("group")
        if band is None:
            continue
        bands.setdefault(band, set()).update(row.get("members") or [])
    return bands


def participation_buckets(book, prospective_band, prospective_members):
    """Bucket ever-contributing traces by their exact set of chart bands.

    The prospective chart is added with the members resolved at delivery time
    (after current withdrawals).  Historical bands keep the contributors
    attributed by their frozen receipts, so a withdrawn trace can still sit in
    a bucket it actually helped form in an earlier chart.
    """
    bands = chart_contributions(book)
    bands.setdefault(prospective_band, set()).update(prospective_members)
    buckets = {}
    all_traces = set().union(*bands.values()) if bands else set()
    for trace in all_traces:
        pattern = frozenset(
            band for band, contributors in bands.items() if trace in contributors
        )
        buckets.setdefault(pattern, []).append(trace)
    return dict(sorted(buckets.items(), key=lambda item: (sorted(item[0]), item[1])))


def describe_buckets(buckets):
    return [
        {
            "bands": sorted(pattern),
            "traces": sorted(names),
            "count": len(names),
        }
        for pattern, names in buckets.items()
    ]


def chart_guard(book, roster, members, request=None):
    minimum = roster["minimum"]
    band = (request or {}).get("group", "?")

    if not members:
        raise InputError(
            "empty-output",
            "No eligible traces remain for delivery",
            409,
        )
    if len(members) < minimum:
        raise InputError(
            "chart-minimum",
            f"Chart band {band!r} has {len(members)} still-eligible complete "
            f"trace(s); the roster minimum is {minimum}. The single-trace-style "
            "chart is rejected and no receipt is written.",
            409,
        )

    buckets = participation_buckets(book, band, members)
    weak = [bucket for bucket in describe_buckets(buckets) if bucket["count"] < minimum]
    if weak:
        details = "; ".join(
            f"bands={bucket['bands']} traces={bucket['traces']} "
            f"count={bucket['count']}<{minimum}"
            for bucket in weak
        )
        raise InputError(
            "chart-contract",
            "The explicit multi-chart protection contract fails for the new "
            f"chart band {band!r}: every non-empty participation bucket must "
            f"have at least {minimum} traces; offending bucket(s): {details}. "
            "The chart is rejected; template, withdrawals and prior receipts "
            "are unchanged and no receipt is written.",
            409,
        )
    return {"minimum": minimum, "buckets": describe_buckets(buckets)}
