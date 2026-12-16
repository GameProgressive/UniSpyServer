"""Discover frontend unit suites recursively for local runs and CI."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Legacy suites outside the automated unit job. Keep new service tests opt-out.
MANUAL = {
    "gamespy/library/encrypt_tests.py",
    "gamespy/natneg/handler_tests.py",
    "gamespy/natneg/request_tests.py",
    "gamespy/natneg/response_tests.py",
    "gamespy/presence_connection_manager/game_tests.py",
    "gamespy/presence_connection_manager/handler_tests.py",
    "gamespy/presence_connection_manager/request_tests.py",
    "gamespy/presence_connection_manager/response_tests.py",
    "gamespy/query_report/game_tests.py",
    "gamespy/query_report/request_tests.py",
    "gamespy/query_report/response_tests.py",
    "gamespy/server_browser/encrypt_tests.py",
    "gamespy/server_browser/game_tests.py",
    "gamespy/server_browser/response_tests.py",
}


def modules() -> list[str]:
    return [
        "frontends.tests." + ".".join(path.with_suffix("").parts)
        for path in sorted(p.relative_to(ROOT) for p in ROOT.rglob("*_tests.py"))
        if path.as_posix() not in MANUAL
    ]


if __name__ == "__main__":
    if "--list" in sys.argv:
        print(*modules(), sep="\n")
    else:
        suite = unittest.defaultTestLoader.loadTestsFromNames(modules())
        raise SystemExit(not unittest.TextTestRunner().run(suite).wasSuccessful())
