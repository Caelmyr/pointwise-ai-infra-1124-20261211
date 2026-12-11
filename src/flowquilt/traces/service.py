from flowquilt.traces.pieces import assemble, collect_pieces, coordinates, group_runs
from flowquilt.validation import InputError, fingerprint, label, object_with


class Traces:
    def __init__(self, reel):
        self.reel = reel

    def spool(self, body):
        object_with(body, ("window", "bundle", "pieces"))
        window = label(body["window"], "window")
        bundle = label(body["bundle"], "bundle")
        with self.reel.open(window, write=True) as book:
            roster = book.need("roster")
            rows = collect_pieces(body["pieces"], roster)
            identity = fingerprint(rows)
            previous = book.get("bundle", bundle)
            if previous:
                if previous["stamp"] != identity:
                    raise InputError(
                        "bundle-conflict", "Same bundle has different coordinates"
                    )
                return previous
            if book.get("seal") is not None:
                raise InputError("spool-closed", "Trace spool is already sealed")
            added = 0
            for row in rows:
                key = f'{row["trace"]}:{row["index"]}'
                old = book.get("tile", key)
                if old is not None and old != row:
                    raise InputError(
                        "coordinate-conflict",
                        "This coordinate was already read differently",
                    )
                if old is None:
                    book.add("tile", key, row)
                    added += 1
            result = {
                "window": window,
                "bundle": bundle,
                "coordinates": len(rows),
                "added": added,
                "stamp": identity,
            }
            book.add("bundle", bundle, result)
            return result

    def seal(self, body):
        object_with(body, ("window",))
        window = label(body["window"], "window")
        with self.reel.open(window, write=True) as book:
            previous = book.get("seal")
            if previous:
                return seal_summary(previous)
            roster = book.need("roster")
            complete, missing = assemble(roster, book.rows("tile"))
            if missing:
                raise InputError(
                    "incomplete-trace",
                    "Some declared traces still have missing coordinates",
                )
            stored = {
                "window": window,
                "traces": complete,
                "digest": fingerprint(complete),
            }
            book.add("seal", "only", stored)
            return seal_summary(stored)

    def gaps(self, window):
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            complete, missing = assemble(roster, book.rows("tile"))
            return {"window": window, "complete": len(complete), "missing": missing}

    def stripe(self, window, trace):
        trace = label(trace, "trace")
        with self.reel.open(label(window, "window")) as book:
            roster = book.need("roster")
            if trace not in roster["marks"]:
                raise InputError("foreign-trace", "Trace is not declared", 404)
            states = coordinates(book.rows("tile")).get(trace, {})
        return {
            "trace": trace,
            "present": group_runs(sorted(states)),
            "states": [
                {"index": index, "state": states[index]} for index in sorted(states)
            ],
        }

    def bundle(self, window, bundle):
        with self.reel.open(label(window, "window")) as book:
            return book.need("bundle", label(bundle, "bundle"))


def seal_summary(stored):
    return {
        "window": stored["window"],
        "complete": len(stored["traces"]),
        "digest": stored["digest"],
    }
