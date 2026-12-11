"""The window log interleaves observations, releases, and real exposures."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from flowquilt.reel.query import history_page, transitions
from flowquilt.validation import InputError, label, natural, wire


class Reel:
    def __init__(self, directory):
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "roll.sqlite3"
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS roll(
                    seq INTEGER PRIMARY KEY,
                    window TEXT NOT NULL,
                    action TEXT NOT NULL,
                    identity TEXT NOT NULL,
                    record TEXT NOT NULL,
                    UNIQUE(window,action,identity)
                );
                CREATE INDEX IF NOT EXISTS windows ON roll(window,seq);
            """)

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def open(self, window, write=False):
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield Pages(db, window)
            except BaseException:
                db.rollback()
                raise
            else:
                db.commit()

    def history(self, window, after=0, limit=20):
        window = label(window, "window")
        after = natural(after, "after")
        limit = natural(limit, "limit", 1, 100)
        with self.open(window) as book:
            book.need("roster")
            return book.history(after, limit)

    def recall(self, window, request):
        with self.open(label(window, "window")) as book:
            return book.need("delivery", label(request, "request"))["receipt"]

    def count(self, window):
        with self.open(label(window, "window")) as book:
            book.need("roster")
            counts = book.counts()
        return {"window": window, "counts": counts}

    def register(self, window):
        with self.open(label(window, "window")) as book:
            book.need("roster")
            stats = transitions(book.index())
        return {"window": window, "milestones": stats}

    def locate(self, window, action, identity):
        action = label(action, "action")
        identity = label(identity, "identity")
        with self.open(label(window, "window")) as book:
            entry = book.need(action, identity)
            if action not in ("bundle", "withdrawal", "delivery"):
                raise InputError(
                    "lookup", "This action does not publish a named receipt", 400
                )
            if action == "delivery":
                entry = entry["receipt"]
            return {
                "window": window,
                "type": action,
                "identity": identity,
                "entry": entry,
            }


class Pages:
    def __init__(self, db, window):
        self.db = db
        self.window = window

    def add(self, action, identity, data):
        self.db.execute(
            "INSERT INTO roll (window,action,identity,record) VALUES (?,?,?,?)",
            (self.window, action, identity, wire(data)),
        )

    def get(self, action, identity="only"):
        item = self.db.execute(
            "SELECT record FROM roll WHERE window = ? AND action = ? AND identity = ?",
            (self.window, action, identity),
        ).fetchone()
        return json.loads(item[0]) if item else None

    def need(self, action, identity="only"):
        item = self.get(action, identity)
        if item is None:
            raise InputError("not-found", f"{action} {identity} is missing", 404)
        return item

    def rows(self, action, by_sequence=False):
        order = "seq" if by_sequence else "identity"
        values = self.db.execute(
            f"SELECT record FROM roll WHERE window = ? AND action = ? ORDER BY {order}",
            (self.window, action),
        )
        return [json.loads(value) for (value,) in values]

    def counts(self):
        values = self.db.execute(
            "SELECT action, COUNT(*) FROM roll WHERE window = ? GROUP BY action",
            (self.window,),
        )
        return dict(values)

    def history(self, after, limit):
        values = self.db.execute(
            "SELECT seq,action,identity FROM roll WHERE window = ? AND seq > ? ORDER BY seq LIMIT ?",
            (self.window, after, limit + 1),
        )
        return history_page(self.window, values, after, limit)

    def index(self):
        return self.db.execute(
            "SELECT seq,action,identity FROM roll WHERE window = ? ORDER BY seq",
            (self.window,),
        )
