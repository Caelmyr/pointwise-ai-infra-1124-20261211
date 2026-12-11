import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from flowquilt.exercise import bench, demo, fuzz
from flowquilt.transport import Server, constant
from flowquilt.validation import InputError, natural, wire
from flowquilt.worktop import COMMANDS, VIEWS, Worktop, values


def settings():
    parser = argparse.ArgumentParser(prog="flowquilt")
    parser.add_argument(
        "--reel", type=Path, default=None, help="persistent window storage"
    )
    modes = parser.add_subparsers(dest="command", required=True)
    for name in COMMANDS:
        modes.add_parser(name).add_argument("document")
    for name, (_, _, positional, optional) in VIEWS.items():
        mode = modes.add_parser(name)
        for field in positional:
            mode.add_argument(field)
        for field in optional:
            mode.add_argument(f"--{field}")
    modes.add_parser("demo")
    speed = modes.add_parser("bench")
    speed.add_argument("--count", type=int, default=1024)
    speed.add_argument("--rounds", type=int, default=5)
    mix = modes.add_parser("fuzz")
    mix.add_argument("--seed", type=int, default=163)
    mix.add_argument("--rounds", type=int, default=32)
    host = modes.add_parser("serve")
    host.add_argument("--port", type=int, default=23011)
    host.add_argument("--host", default="127.0.0.1")
    return parser


def input_json(name):
    if name == "-":
        name = sys.stdin.read()
    elif name.startswith("@"):
        name = Path(name[1:]).read_text(encoding="utf-8")
    return json.loads(name, parse_constant=constant)


def dispatch(args, factory):
    action = args.command
    if action == "bench":
        return bench(
            natural(args.count, "count", 1, 65536),
            natural(args.rounds, "rounds", 1, 20),
        )
    if action == "fuzz":
        return fuzz(args.seed, natural(args.rounds, "rounds", 1, 100))
    if action == "demo" and args.reel is None:
        with TemporaryDirectory() as path:
            return demo(factory(path))
    if args.reel is None:
        raise InputError("reel", "Point --reel at a persistent directory", 400)
    worktop = factory(args.reel)
    if action == "demo":
        return demo(worktop)
    if action == "serve":
        with Server(
            (args.host, natural(args.port, "port", 0, 65535)), worktop
        ) as server:
            print(wire({"port": server.server_port}), flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
        return None
    if action in COMMANDS:
        return worktop.invoke(action, input_json(args.document))
    required, optional = VIEWS[action][2:]
    body = {
        key: getattr(args, key)
        for key in (*required, *optional)
        if getattr(args, key) is not None
    }
    return worktop.invoke(action, values(action, body))


def main(argv=None, factory=Worktop):
    args = settings().parse_args(argv)
    try:
        record = dispatch(args, factory)
        if record is not None:
            print(wire(record))
        return 0
    except InputError as error:
        print(wire({"code": error.code, "message": str(error)}), file=sys.stderr)
    except (OSError, ValueError, RecursionError) as error:
        print(wire({"code": "input", "message": str(error)}), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
