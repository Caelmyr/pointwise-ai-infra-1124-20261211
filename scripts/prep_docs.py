#!/usr/bin/env python3
"""Prepare CLI documents from the Flowquilt fixture envelopes.

Usage: python3 -I scripts/prep_docs.py fixtures WORK/docs

The fixture files are data (the ``{roster, bundles}`` envelopes); this splitter
writes the roster document and each bundle document the CLI expects, plus the
fixed delivery request bodies used by the contract rerun.
"""

import json
import sys
from pathlib import Path


def main():
    fixtures = Path(sys.argv[1])
    docs = Path(sys.argv[2])
    docs.mkdir(parents=True, exist_ok=True)

    for name in ("drift", "quiet"):
        envelope = json.loads((fixtures / f"{name}.json").read_text(encoding="utf-8"))
        (docs / f"{name}-roster.json").write_text(
            json.dumps(envelope["roster"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        for bundle in envelope["bundles"]:
            bid = bundle["bundle"]
            (docs / f"{name}-bundle-{bid}.json").write_text(
                json.dumps(bundle, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    requests = {
        "seal-drift.json": {"window": "drift"},
        "seal-quiet.json": {"window": "quiet"},
        "req-drift-vault-full.json": {
            "window": "drift", "group": "full", "route": "vault", "request": "vault-full"
        },
        "req-drift-chart-blocked.json": {
            "window": "drift", "group": "full", "route": "chart", "request": "chart-forbidden"
        },
        "req-quiet-chart-full.json": {
            "window": "quiet", "group": "full", "route": "chart", "request": "quiet-morning"
        },
        "req-alpha-1.json": {
            "window": "drift", "group": "alpha", "route": "chart", "request": "alpha-1"
        },
        "req-beta-1.json": {
            "window": "drift", "group": "beta", "route": "chart", "request": "beta-1"
        },
        "req-gamma-1.json": {
            "window": "drift", "group": "gamma", "route": "chart", "request": "gamma-1"
        },
        "req-narrow-after-one.json": {
            "window": "drift", "group": "narrow", "route": "chart",
            "request": "narrow-after-one",
        },
        "req-alpha-multi.json": {
            "window": "drift", "group": "alpha", "route": "chart", "request": "alpha-multi"
        },
    }
    for filename, body in requests.items():
        (docs / filename).write_text(
            json.dumps(body, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"prepared {len(list(docs.iterdir()))} documents in {docs}")


if __name__ == "__main__":
    main()
