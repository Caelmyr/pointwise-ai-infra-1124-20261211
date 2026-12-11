from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from flowquilt.exercise import declaration, piece
from flowquilt.worktop import Worktop


class WindowCase(TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.worktop = Worktop(self.home)

    def invoke(self, name, value=None, **query):
        return self.worktop.invoke(name, value if value is not None else query)

    def declare(self, window="shift", count=4):
        return self.invoke("declare", declaration(window, count))

    def load(self, *rows, window="shift", name="transport"):
        return self.invoke("spool", window=window, bundle=name, pieces=list(rows))

    def sealed(self, window="shift", mode="mixed"):
        self.declare(window)
        rows = [
            piece(f"t{i:02}", "ABCA" if mode == "forward" or i % 2 else "ACBA")
            for i in range(4)
        ]
        self.load(*rows, window=window)
        return self.invoke("seal", window=window)

    def chart(self):
        self.sealed()
        return self.invoke("issue", window="shift")

    def send(self, group="full", route="chart", request="first"):
        return self.invoke(
            "deliver", window="shift", group=group, route=route, request=request
        )

    def withdraw(self, *members, notice="remove"):
        return self.invoke(
            "withdraw",
            window="shift",
            members=list(members),
            notice=notice,
            reason="Changed consent",
        )
