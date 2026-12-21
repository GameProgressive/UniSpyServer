"""One strictly local request over inherited anonymous pipes."""

import json
import sys
from pathlib import Path

if __name__ == "__main__":
    # The isolated interpreter ignores PYTHONPATH and the caller's working directory.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "frontends.verification"
    from .operations import OPERATIONS

    try:
        operation, args = json.load(sys.stdin.buffer)
        result = OPERATIONS[operation](*args)
        json.dump(result, sys.stdout, allow_nan=False)
    except (TypeError, ValueError, KeyError, OverflowError):
        # Do not put a credential or a raw packet in a diagnostic.
        sys.exit(2)
