"""Discover backend-only suites without loading frontend or integration packages."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Legacy manual tests require separately provisioned state.
MANUAL = {
    "gamespy/chat/lib_tests.py",
    "gamespy/chat/room_tests.py",
    "gamespy/game_status/handler_tests.py",
    "gamespy/natneg/nat_detection_tests.py",
    "gamespy/presence_search_player/data_fetch_tests.py",
    "gamespy/query_report/data_fetch_tests.py",
    "gamespy/query_report/handler_tests.py",
    "gamespy/server_browser/data_fetch_tests.py",
    "gamespy/server_browser/filter_tests.py",
    "gamespy/server_browser/full_info_tests.py",
    "gamespy/web_services/handler_tests.py",
}


def modules() -> list[str]:
    return [
        "backends.tests." + ".".join(path.with_suffix("").parts)
        for path in sorted(p.relative_to(ROOT) for p in ROOT.rglob("*_tests.py"))
        if path.as_posix() not in MANUAL
    ]


if __name__ == "__main__":
    if "--list" in sys.argv:
        print(*modules(), sep="\n")
    else:
        suite = unittest.defaultTestLoader.loadTestsFromNames(modules())
        raise SystemExit(not unittest.TextTestRunner().run(suite).wasSuccessful())
