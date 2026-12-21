"""Private IPC to the operator's frontend. No network or client-selected commands."""

import json
import subprocess
import sys
from pathlib import Path
from threading import BoundedSemaphore
from typing import Any

_WORKER = (
    Path(__file__).resolve().parents[2] / "frontends" / "verification" / "worker.py"
)
_slots = BoundedSemaphore(4)


def run(operation: str, *args: object) -> Any:
    with _slots:
        try:
            child = subprocess.run(
                [sys.executable, "-I", str(_WORKER)],
                input=json.dumps([operation, args], allow_nan=False).encode(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise RuntimeError("Frontend verifier unavailable") from None
    if child.returncode == 2 and _WORKER.is_file():
        raise ValueError("Invalid protocol input")
    if child.returncode:
        raise RuntimeError("Frontend verifier failed")
    try:
        return json.loads(child.stdout)
    except ValueError:
        raise RuntimeError("Invalid frontend verifier reply") from None
