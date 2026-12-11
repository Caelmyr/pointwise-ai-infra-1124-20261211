import json
import re
from hashlib import sha256


class InputError(ValueError):
    def __init__(self, code, text, status=409):
        super().__init__(text)
        self.code = code
        self.status = status


def object_with(value, names, optional=()):
    if (
        not isinstance(value, dict)
        or set(names) - value.keys()
        or value.keys() - set(names) - set(optional)
    ):
        raise InputError("fields", "Unexpected or missing object fields", 400)
    return value


def label(item, kind):
    if not isinstance(item, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}", item
    ):
        raise InputError("label", f"Invalid {kind}", 400)
    return item


def natural(item, kind, minimum=0, maximum=10**8):
    if type(item) is not int or not minimum <= item <= maximum:
        raise InputError("number", f"Invalid {kind}", 400)
    return item


def sequence(value, kind, maximum=2048):
    if not isinstance(value, list) or len(value) > maximum:
        raise InputError("list", f"Invalid {kind}", 400)
    return value


def wire(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def fingerprint(value):
    return sha256(wire(value).encode()).hexdigest()


def checked_stamp(value, kind):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise InputError("stamp", f"Invalid {kind}", 400)
    return value
