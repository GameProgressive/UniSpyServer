"""List backend and cross-layer suites. Run frontend tests separately."""

from pathlib import Path

SRC = Path(__file__).resolve().parents[1]

# Existing manual backend suites are outside the disposable CI environment.
MANUAL = {
    "gamespy/chat/lib_tests.py",
    "gamespy/chat/room_tests.py",
    "gamespy/game_status/handler_tests.py",
    "gamespy/natneg/handler_tests.py",
    "gamespy/natneg/nat_detection_tests.py",
    "gamespy/presence_connection_manager/handler_tests.py",
    "gamespy/presence_search_player/data_fetch_tests.py",
    "gamespy/presence_search_player/handler_tests.py",
    "gamespy/query_report/data_fetch_tests.py",
    "gamespy/query_report/handler_tests.py",
    "gamespy/server_browser/data_fetch_tests.py",
    "gamespy/server_browser/filter_tests.py",
    "gamespy/server_browser/full_info_tests.py",
    "gamespy/server_browser/handler_tests.py",
    "gamespy/web_services/handler_tests.py",
}


def modules() -> list[str]:
    backend = SRC / "backends/tests"
    integration = SRC / "tests/integration"
    return [
        ".".join(path.relative_to(SRC).with_suffix("").parts)
        for root in (backend, integration)
        for path in sorted(root.rglob("*_tests.py"))
        if root != backend or path.relative_to(root).as_posix() not in MANUAL
    ]


if __name__ == "__main__":
    print(*modules(), sep="\n")
