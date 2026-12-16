"""Select a single route for a game pair or a shared chat room."""

from dataclasses import dataclass
from secrets import randbelow
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

import core.contracts.base as core
from backends.library.database.expiry import prune
from backends.library.database.protocols.gamespy import GamespyPeerchatRelayAllocations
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


def resolve_channel_relay(
    info: core.ClientInfo, channel: str, session: Session
) -> str | None:
    """Reuse a UDP endpoint for verified Chat members without changing membership."""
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
    prune(session, "gamespy.peerchat_relay_allocations")
    allocation = f"{1 + randbelow(2147483646)} {relay.public_ip} {relay.public_port}"
    incoming = pg.insert(GamespyPeerchatRelayAllocations).values(
        {
            "channel": sa.bindparam("channel"),
            "allocation": sa.bindparam("allocation"),
            "expires_at": (
                sa.func.clock_timestamp()
                + sa.cast(sa.literal("60 seconds"), pg.INTERVAL)
            ),
        }
    )
    reply = session.scalar(
        incoming.on_conflict_do_update(
            index_elements=["channel"],
            set_={
                "allocation": incoming.excluded.allocation,
                "expires_at": incoming.excluded.expires_at,
            },
            where=(
                GamespyPeerchatRelayAllocations.expires_at <= sa.func.clock_timestamp()
            ),
        )
        .returning(GamespyPeerchatRelayAllocations.allocation)
        .execution_options(dml_strategy="orm"),
        {"channel": channel, "allocation": allocation},
    )
    if reply is None:
        reply = session.scalar(
            sa.select(GamespyPeerchatRelayAllocations.allocation)
            .select_from(GamespyPeerchatRelayAllocations)
            .where(
                sa.and_(
                    (
                        GamespyPeerchatRelayAllocations.channel
                        == sa.bindparam("channel")
                    ),
                    (
                        GamespyPeerchatRelayAllocations.expires_at
                        > sa.func.clock_timestamp()
                    ),
                )
            ),
            {"channel": channel},
        )
    return reply
