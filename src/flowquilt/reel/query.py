"""Readers for the append-only shelf index."""


def transitions(rows):
    summary = {}
    for seq, action, key in rows:
        current = summary.setdefault(
            action, {"action": action, "first": seq, "last": seq, "count": 0}
        )
        current["last"] = seq
        current["count"] += 1
        current["latest_identity"] = key
    return sorted(summary.values(), key=lambda row: row["first"])


def history_page(window, rows, after, limit):
    items = [
        {"seq": seq, "action": action, "identity": key} for seq, action, key in rows
    ]
    page = items[:limit]
    return {
        "window": window,
        "events": page,
        "after": page[-1]["seq"] if page else after,
        "more": len(items) > limit,
    }
