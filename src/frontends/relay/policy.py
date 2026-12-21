"""Set admission and idle lease policy before asking a listener for a socket."""

from core.contracts.relay import CreateRelay, address
from core.settings import runtime_options


def plan(request: CreateRelay) -> CreateRelay:
    maximum = int(runtime_options.get("UNISPY_URS_MAX_PARTICIPANTS", "8"))
    timeout = int(runtime_options.get("UNISPY_URS_SESSION_TTL_SECS", "120"))
    if not 1 <= maximum <= 64 or not 1 <= timeout <= 86400:
        raise ValueError("Invalid relay policy")
    members = {address(peer) for peer in request.participants}
    limit = request.max_participants or maximum
    if request.is_pair:
        if len(members) != 2 or len(request.participants) != 2:
            raise ValueError("Pair relay requires two distinct game endpoints")
        limit = min(limit, 2)
    if (
        len(members) > limit
        or limit > maximum
        or (request.reuse_label and not request.label)
    ):
        raise ValueError("Invalid session capacity or label")
    return request.model_copy(
        update={
            "max_participants": limit,
            "ttl_secs": min(request.ttl_secs or timeout, timeout),
            "participants": [f"{host}:{port}" for host, port in sorted(members)],
        }
    )


def matches(request: CreateRelay, record: dict) -> bool:
    """Never return a reused socket whose initial membership or capacity differs."""
    if record.get("protocol", "gamespy") != request.protocol:
        return False
    if record.get("kind") != request.kind or record.get("label") != request.label:
        return False
    if record.get("max_participants") != request.max_participants:
        return False
    if request.is_pair:
        initial = record.get("initial_participants")
        return (
            isinstance(initial, list)
            and len(initial) == 2
            and sorted(initial) == request.participants
        )
    return True


def token() -> str:
    value = runtime_options.get("UNISPY_URS_API_TOKEN", "")
    if not (
        len(value) >= 32
        and value.isascii()
        and value.isprintable()
        and " " not in value
    ):
        raise ValueError("Set UNISPY_URS_API_TOKEN (32+ characters)")
    return value
