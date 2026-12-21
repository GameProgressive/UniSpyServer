"""Select a single route for a game pair or a shared chat room."""

from dataclasses import dataclass

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

import core.contracts.base as core
from backends.library.database.expiry import prune
from backends.library.database.protocols.gamespy import GamespyPeerchatRelayAllocations
from core.contracts.relay import Address


@dataclass(frozen=True)
class ObservedPeer:
    listener: UUID | str
    endpoint: Address


@dataclass(frozen=True)
class PairRoute:
    peers: tuple[Address, Address]
    remote: bool


def allocate_pair(
    info: core.ClientInfo, peers: list[ObservedPeer], *, remote: bool
) -> PairRoute | None:
    if len(peers) != 2 or peers[0].endpoint == peers[1].endpoint:
        return None
    if not remote and any(str(peer.listener) != str(info.server_id) for peer in peers):
        return None
    return PairRoute((peers[0].endpoint, peers[1].endpoint), remote)


def resolve_channel_relay(key: int, channel: str, session: Session) -> str | None:
    """Reuse a UDP endpoint for verified Chat members without changing membership."""
    from backends.library.database.pg_orm import RelayServerCaches

    relay = (
        session.query(RelayServerCaches)
        .order_by(RelayServerCaches.client_count, RelayServerCaches.server_id)
        .first()
    )
    if not relay:
        return None
    prune(session, "gamespy.peerchat_relay_allocations")
    allocation = f"{key} {relay.public_ip} {relay.public_port}"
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
