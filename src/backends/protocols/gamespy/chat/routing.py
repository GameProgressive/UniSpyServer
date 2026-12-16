"""PeerChat routes channels to frontends and private messages to TCP endpoints."""

from uuid import UUID

from sqlalchemy.orm import Session

from backends.library.database.pg_orm import ChatChannelUserCaches
from backends.services.chat.service import ChatService, Recipient

from . import data


def channel_servers(members: list[ChatChannelUserCaches]) -> list[UUID]:
    return ChatService.broadcast(
        Recipient(m.nick_name, UUID(str(m.server_id))) for m in members
    )


def private_endpoint(db: Session, nick: str) -> tuple[UUID, str] | None:
    user = data.get_user_cache_by_nick_name(nick, db)
    if not user or not user.user_name or not user.nick_name:
        return None
    endpoint = (UUID(str(user.server_id)), f"{user.remote_ip}:{user.remote_port}")
    routes = ChatService.whisper(nick, [Recipient(user.nick_name, endpoint)])
    return routes[0] if routes else None
