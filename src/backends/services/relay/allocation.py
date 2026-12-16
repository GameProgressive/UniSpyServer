"""Select a single route for a game pair or a shared chat room."""

from dataclasses import dataclass
from secrets import randbelow
from uuid import UUID

from sqlalchemy.orm import Session

import core.contracts.base as core
from core.contracts.relay import Address, CreateRelay
from core.settings import runtime_options

from .handlers import allocate


@dataclass(frozen=True)
class ObservedPeer:
    listener: UUID | str
    endpoint: Address


@dataclass(frozen=True)
class PairRoute:
    ip: str
    port: int
    local_peers: tuple[Address, Address] | None = None


def allocate_pair(
    info: core.ClientInfo, cookie: int, peers: list[ObservedPeer], session: Session
) -> PairRoute | None:
    if len(peers) != 2 or peers[0].endpoint == peers[1].endpoint:
        return None
    if not runtime_options.get("UNISPY_URS_API_URL"):
        if any(str(peer.listener) != str(info.server_id) for peer in peers):
            return None
        # The listener supplies its actual socket address before encoding CONNECT.
        return PairRoute("0.0.0.0", 0, (peers[0].endpoint, peers[1].endpoint))
    result = allocate(
        info,
        CreateRelay(
            kind="natneg",
            label=f"natneg:{cookie & 0xFFFFFFFF:08x}",
            reuse_label=True,
            participants=[f"{p.endpoint[0]}:{p.endpoint[1]}" for p in peers],
            max_participants=2,
        ),
        session,
    )
    # A failed remote reservation must never split the pair across two nodes.
    return PairRoute(result[1], result[2]) if result else None


def allocate_room(
    info: core.ClientInfo, channel: str, session: Session, store
) -> str | None:
    """Only call after verifying channel membership. TCP peers are not UDP members."""
    if runtime_options.get("UNISPY_URS_API_URL"):
        result = allocate(
            info,
            CreateRelay(kind="peerchat", label=f"peerchat:{channel}", reuse_label=True),
            session,
        )
        return " ".join(map(str, result)) if result else None
    from backends.library.database.pg_orm import RelayServerCaches

    relay = (
        session.query(RelayServerCaches)
        .order_by(RelayServerCaches.client_count, RelayServerCaches.server_id)
        .first()
    )
    if not relay:
        return None
    name = f"unispy:peerchat:relay:{channel}"
    allocation = f"{1 + randbelow(2147483646)} {relay.public_ip} {relay.public_port}"
    store.set(name, allocation, nx=True, ex=60)
    reply = store.get(name)
    return str(reply) if reply else None
