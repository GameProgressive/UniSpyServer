"""Keep wire proofs on the device. Only one-use lease IDs cross the gateway."""

from collections import OrderedDict
from hmac import compare_digest
from secrets import token_hex
from threading import Lock

_pending: OrderedDict[tuple[str, str, str], tuple[str, str]] = OrderedDict()
_lock = Lock()


def issue(scope: str, path: str, pid: str, expected: str) -> str:
    key = scope, path, pid
    lease = token_hex(16)
    with _lock:
        _pending[key] = expected, lease
        _pending.move_to_end(key)
        if len(_pending) > 32768:
            _pending.popitem(last=False)
    return lease


def consume(scope: str, path: str, pid: str, supplied: str) -> str:
    with _lock:
        pair = _pending.pop((scope, path, pid), None)
    if pair and supplied.isascii() and compare_digest(pair[0], supplied.lower()):
        return pair[1]
    # Still dispatch the failed attempt so storage consumes the pending row.
    return ""
