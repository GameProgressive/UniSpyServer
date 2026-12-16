"""List cross-layer suites, optionally including backend suites for local runs."""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "integration"
# These legacy SDK replays need manually seeded accounts or game data.
MANUAL = {
    "gamespy/natneg/handler_tests.py",
    "gamespy/presence_connection_manager/handler_tests.py",
    "gamespy/presence_search_player/handler_tests.py",
    "gamespy/server_browser/handler_tests.py",
}


def modules(*, integration_only: bool = False) -> list[str]:
    suites = []
    if not integration_only:
        from backends.tests.test_runner import modules as backend_modules

        suites.extend(backend_modules())
    suites.extend(
        "tests.integration." + ".".join(path.with_suffix("").parts)
        for path in sorted(p.relative_to(ROOT) for p in ROOT.rglob("*_tests.py"))
        if path.as_posix() not in MANUAL
    )
    return suites


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--integration-only", action="store_true")
    args = parser.parse_args()
    print(*modules(integration_only=args.integration_only), sep="\n")
