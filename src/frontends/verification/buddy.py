"""Map wire signatures back to the exact pending request shown on this device."""

from collections import OrderedDict
from threading import Lock
from .operations import buddy_signatures

_pending: OrderedDict[str, str] = OrderedDict()
_lock = Lock()


def sign(reference: str) -> str:
    sender, receiver, ident, stamp = reference.split(":", 3)
    signature = buddy_signatures([(int(sender), int(receiver), int(ident), stamp)])[0]
    with _lock:
        _pending[signature] = reference
        if len(_pending) > 4096:
            _pending.popitem(last=False)
    return signature


def resolve(signature: str) -> str:
    with _lock:
        return _pending.get(signature, "")
