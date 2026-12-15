from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatChannelUserCaches,
    ChatUserCaches,
    Games,
    Profiles,
    SubProfiles,
    Users,
    get_engine,
)
from backends.protocols.gamespy.partner import local_accounts
from core.contracts.chat.exceptions import (
    ChatException,
    LoginFailedException,
    NickNameInUseException,
    NoSuchNickException,
    NoUniqueNickException,
)
from core.contracts.chat.requests import ListRequest
from core.contracts.chat.results import ListResult, WhoIsResult


def resolve_chat_login(
    *,
    namespace_id: int,
    password_hash: str,
    unique_nick: str | None,
    nick: str | None,
    email: str | None,
    session: Session,
) -> tuple[int, int, str]:
    """Resolve one authenticated identity before reserving a Chat nickname."""
    query = (
        session.query(Users.id, Profiles.id, Profiles.nick, SubProfiles.unique_nick)
        .select_from(Users)
        .join(Profiles, Users.id == Profiles.user_id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            Users.password == password_hash,
            local_accounts(),
            Users.banned.is_(False),
            Users.deleted.is_(False),
            SubProfiles.namespace_id == namespace_id,
        )
    )
    if unique_nick:
        query = query.where(SubProfiles.unique_nick == unique_nick)
    elif nick and email:
        query = query.where(Profiles.nick == nick, Users.email == email)
    else:
        raise LoginFailedException("Invalid login")
    rows = query.distinct().limit(2).all()
    if len(rows) != 1 or not password_hash:
        raise LoginFailedException("Invalid login")
    user_id, profile_id, profile_nick, canonical = rows[0]
    # ciSendNick uses the profile nick only for namespace-zero profile login.
    name = profile_nick if not unique_nick and namespace_id == 0 else canonical
    if (
        not name
        or name == "*"
        or name.startswith(":")
        or any(c.isspace() for c in name)
    ):
        raise NoUniqueNickException("No usable nickname")
    return user_id, profile_id, name


def is_nick_exist(nick_name: str, session: Session) -> bool:
    c = session.query(ChatUserCaches.nick_name).count()
    return c == 1


def get_secret_key_by_game_name(game_name: str, session: Session) -> str | None:
    result = session.query(Games.secret_key).where(Games.game_name == game_name).first()
    return result[0] if result else None


def create_user_cache(cache: ChatUserCaches, session: Session) -> Session:
    session.add(cache)
    session.flush()
    return session


def nick_and_email_login(
    nick_name: str, email: str, password_hash: str, session: Session
) -> tuple[int, int, bool, bool]:
    """
    return
        userid, profileid, emailverified, banned
    """
    assert isinstance(nick_name, str)
    assert isinstance(email, str)
    assert isinstance(password_hash, str)

    result = (
        session.query(Users.id, Profiles.id, Users.email_verified, Users.banned)
        .join(Profiles, (Users.id == Profiles.user_id))
        .where(
            Users.email == email,
            Profiles.nick == nick_name,
            Users.password == password_hash,
        )
        .first()
    )
    if TYPE_CHECKING:
        result = cast(tuple[int, int, bool, bool], result)
    if result is None:
        # fmt: off
        raise ChatException(f"Can not find user with nickname:{nick_name} in database.")
        # fmt on

    return result


def uniquenick_login(
    uniquenick: str, namespace_id: int, session: Session
) -> tuple[int, int, bool, bool]:
    """
    return
        userid, profileid, emailverified, banned
    """
    assert isinstance(uniquenick, str)
    assert isinstance(namespace_id, int)

    result = (
        session.query(Users.id, Profiles.id, Users.email_verified, Users.banned)
        .join(Profiles, (Users.id == Profiles.user_id))
        .join(Profiles, (Profiles.id == SubProfiles.profile_id))
        .where(
            SubProfiles.namespace_id == namespace_id,
            SubProfiles.unique_nick == uniquenick,
        )
        .first()
    )
    if result is None:
        # fmt: off
        raise ChatException(f"Can not find user with uniquenick:{uniquenick} in database.")
        # fmt on
    if TYPE_CHECKING:
        result = cast(tuple[int, int, bool, bool], result)
    return result


# region User


def is_cdkey_valid(cdkey: str, session: Session) -> bool:
    result = session.query(SubProfiles).where(SubProfiles.cd_key_enc == cdkey).count()
    return result != 0


# region Channel


def is_channel_exist(channel_name: str, game_name: str, session: Session) -> bool:
    channel_count = (
        session.query(ChatChannelCaches)
        .where(
            ChatChannelCaches.channel_name == channel_name,
            ChatChannelCaches.game_name == game_name,
        )
        .count()
    )
    return channel_count == 1


def add_channel(channel: ChatChannelCaches, session: Session):
    session.add(channel)
    session.flush()


def get_channel_by_name_and_game(
    channel_name: str, game_name: str, session: Session
) -> ChatChannelCaches | None:
    channel = (
        session.query(ChatChannelCaches)
        .where(
            ChatChannelCaches.channel_name == channel_name,
            ChatChannelCaches.game_name == game_name,
        )
        .first()
    )
    return channel


def get_channel_by_name(
    channel_name: str, session: Session
) -> ChatChannelCaches | None:
    channel = (
        session.query(ChatChannelCaches)
        .where(ChatChannelCaches.channel_name == channel_name)
        .first()
    )
    return channel


def get_channel_user_list_by_channel_name(
    channel_name: str,
) -> list[ChatChannelUserCaches]:
    with Session(get_engine()) as session:
        chan_users = (
            session.query(ChatChannelUserCaches)
            .where(ChatChannelUserCaches.channel_name == channel_name)
            .all()
        )
    return chan_users


def get_channel_by_name_and_ip_port(
    channel_name: str, ip: str, port: int, session: Session
) -> ChatChannelCaches | None:
    assert isinstance(channel_name, str)
    assert isinstance(ip, str)
    assert isinstance(port, int)

    result = (
        session.query(ChatChannelCaches)
        .join(ChatChannelUserCaches)
        .where(
            ChatChannelUserCaches.channel_name == channel_name,
            ChatChannelUserCaches.remote_ip == ip,
            ChatChannelUserCaches.remote_port == port,
        )
        .first()
    )
    return result


def check_channel_user_trash_data(
    channel: ChatChannelCaches, user: ChatUserCaches, session: Session
):
    expire_time = datetime.now() - timedelta(minutes=2)
    assert isinstance(channel.channel_name, str)
    assert isinstance(user.nick_name, str)
    exist_user = get_channel_user_cache_by_nick_name(
        channel.channel_name, user.nick_name, session
    )
    if exist_user is not None:
        if exist_user.update_time <= expire_time:  # type: ignore
            session.delete(exist_user)
            session.flush()
        else:
            raise NoSuchNickException(
                "There are two same channel user cache in database"
            )

    # session.commit()


def get_channel_user_cache_by_nick_name(
    channel_name: str, nick_name: str, session: Session
) -> ChatChannelUserCaches | None:
    assert isinstance(channel_name, str)
    assert isinstance(nick_name, str)

    result = (
        session.query(ChatChannelUserCaches)
        .where(
            ChatChannelUserCaches.channel_name == channel_name,
            ChatChannelUserCaches.nick_name == nick_name,
        )
        .first()
    )
    return result


def get_channel_user_cache_by_name_and_ip_port(
    channel_name: str, ip: str, port: int, session: Session
) -> ChatChannelUserCaches | None:
    result = (
        session.query(ChatChannelUserCaches)
        .where(
            ChatChannelUserCaches.channel_name == channel_name,
            ChatChannelUserCaches.remote_ip == ip,
            ChatChannelUserCaches.remote_port == port,
        )
        .first()
    )
    return result


def get_channel_user_caches_by_name(
    channel_name: str, session: Session
) -> list[ChatChannelUserCaches]:
    assert isinstance(channel_name, str)

    result: list[ChatChannelUserCaches] = (
        session.query(ChatChannelUserCaches)
        .where(ChatChannelUserCaches.channel_name == channel_name)
        .all()
    )
    return result


def db_flush(session: Session):
    session.flush()


def get_user_cache_by_nick_name(
    nick_name: str, session: Session
) -> ChatUserCaches | None:
    result = (
        session.query(ChatUserCaches)
        .where(ChatUserCaches.nick_name == nick_name)
        .first()
    )
    return result


def get_user_cache_by_user_name(
    user_name: str, session: Session
) -> ChatUserCaches | None:
    result = (
        session.query(ChatUserCaches)
        .where(ChatUserCaches.user_name == user_name)
        .first()
    )
    return result


def get_user_cache_by_ip(
    server_id: UUID, ip: str, port: int, session: Session
) -> ChatUserCaches | None:
    result = (
        session.query(ChatUserCaches)
        .where(
            ChatUserCaches.server_id == server_id,
            ChatUserCaches.remote_ip == ip,
            ChatUserCaches.remote_port == port,
        )
        .first()
    )
    return result


def get_whois_result(nick: str, session: Session) -> WhoIsResult:
    """
    nick is unique in chat
    """

    info = session.query(ChatUserCaches).first()

    if info is None:
        raise NoSuchNickException(f"User not find by nick name:{nick}.")
    channels = (
        session.query(ChatChannelUserCaches.channel_name)
        .join(
            ChatUserCaches,
            ChatChannelUserCaches.nick_name == ChatUserCaches.nick_name,
        )
        .where(ChatChannelUserCaches.nick_name == info.nick_name)
        .all()
    )

    if info.nick_name is None:
        raise ChatException("nick name is missing")
    if info.user_name is None:
        raise ChatException("user name is missing")

    assert isinstance(info.nick_name, str)
    assert isinstance(info.user_name, str)
    assert isinstance(info.remote_ip, str)
    assert isinstance(channels, list)
    re = WhoIsResult(
        nick_name=info.nick_name,
        user_name=info.user_name,
        public_ip_address=info.remote_ip,
        joined_channels=list(channels[0]),
    )

    return re


def remove_channel_user_cache_by_ip(
    server_id: UUID, ip: str, port: int, session: Session
):
    (
        session.query(ChatChannelUserCaches)
        .join(
            ChatUserCaches, ChatChannelUserCaches.nick_name == ChatUserCaches.nick_name
        )
        .where(
            ChatUserCaches.server_id == server_id,
            ChatUserCaches.remote_ip == ip,
            ChatUserCaches.remote_port == port,
        )
        .delete()
    )
    session.flush()


def remove_user_cache_by_ip(server_id: UUID, ip: str, port: int, session: Session):
    session.query(ChatUserCaches).where(
        ChatUserCaches.server_id == server_id,
        ChatUserCaches.remote_ip == ip,
        ChatUserCaches.remote_port == port,
    ).delete()
    session.flush()


def remove_user_cache(cache: ChatUserCaches, session: Session):
    session.delete(cache)
    session.flush()


def remove_channel(cache: ChatChannelCaches, session: Session) -> None:
    assert isinstance(cache, ChatChannelCaches)

    session.delete(cache)
    session.flush()


def remove_user(cache: ChatChannelUserCaches, session: Session):
    assert isinstance(cache, ChatChannelUserCaches)

    session.delete(cache)
    session.flush()


def is_user_exist(ip: str, port: int, session: Session) -> bool:
    user_count = (
        session.query(ChatChannelUserCaches)
        .where(
            ChatChannelUserCaches.remote_ip == ip,
            ChatChannelUserCaches.remote_port == port,
        )
        .count()
    )
    return user_count == 1


def update_client(cache: ChatChannelUserCaches, session: Session):
    assert isinstance(cache, ChatChannelUserCaches)

    session.flush()


def add_invited(channel_name: str, client_ip: str, client_port: int, session: Session):
    pass


def list_channels(
    request: ListRequest, user: ChatUserCaches, session: Session
) -> list[ListResult.ListInfo]:
    """Count all members and test visibility in a single grouped query."""
    if request.max_number_of_channels == 0:
        return []
    channel = ChatChannelCaches
    member = ChatChannelUserCaches
    is_member = func.count(member.id).filter(
        member.nick_name == user.nick_name,
        member.server_id == user.server_id,
        member.remote_ip == user.remote_ip,
        member.remote_port == user.remote_port,
    )
    rows = (
        session.query(channel, func.count(member.id), is_member)
        .join(member, member.channel_name == channel.channel_name)
        .group_by(channel.channel_name)
        .order_by(channel.channel_name)
    )
    pattern = request.filter.strip()
    if pattern and pattern != "*":
        # Only IRC '*' and '?' act as wildcards, never SQL '%' or '_'.
        mask = (
            pattern.replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_")
            .replace("*", "%")
            .replace("?", "_")
        )
        rows = rows.filter(
            or_(
                channel.channel_name.ilike(mask, escape="!"),
                channel.room_name.ilike(mask, escape="!"),
            )
        )
    result = []
    for room, count, joined in rows.yield_per(128):
        if not joined and ("s" in room.modes or "p" in room.modes):
            continue
        keys = None
        if request.include_channel_keys:
            keys = {}
            if room.topic:
                keys["topic"] = room.topic
            if room.max_num_user:
                keys["limit"] = str(room.max_num_user)
            if room.password:
                keys["key"] = "1"
            for name, value in sorted(room.key_values.items()):
                if (
                    name
                    and value not in (None, "")
                    and name not in ("topic", "limit", "key")
                ):
                    keys[name] = str(value)
        result.append(
            ListResult.ListInfo(
                channel_name=room.channel_name,
                total_channel_user=count,
                channel_topic=room.topic or "",
                channel_keys=keys,
            )
        )
        if len(result) == request.max_number_of_channels:
            break
    return result


def create_channel_user_caches(chan_user: ChatChannelUserCaches, session: Session):
    session.add(chan_user)
    session.flush()


def get_channel_user_caches(channel_name: str, session: Session) -> list[dict]:
    result: list[ChatChannelUserCaches] = (
        session.query(ChatChannelUserCaches)
        .join(
            ChatChannelCaches,
            ChatChannelCaches.channel_name == ChatChannelUserCaches.channel_name,
        )
        .join(
            ChatUserCaches,
            ChatUserCaches.user_name == ChatChannelUserCaches.user_name,
        )
        .where(ChatChannelUserCaches.channel_name == channel_name)
        .all()
    )
    data = []
    for r in result:
        temp = {}
        temp["channel_name"] = r.channel_name
        temp["user_name"] = r.user_name
        temp["public_ip_addr"] = r.remote_ip
        temp["nick_name"] = r.nick_name
        data.append(temp)
    return data


def get_channel_user_cache_by_ip(ip: str, port: int, session: Session) -> list[dict]:
    result: list[ChatChannelUserCaches] = (
        session.query(ChatChannelUserCaches)
        .join(
            ChatChannelCaches,
            ChatChannelCaches.channel_name == ChatChannelUserCaches.channel_name,
        )
        .join(
            ChatUserCaches,
            ChatUserCaches.user_name == ChatChannelUserCaches.user_name,
        )
        .where(
            ChatUserCaches.remote_ip == ip,
            ChatUserCaches.remote_port == port,
        )
        .all()
    )
    data = []
    for r in result:
        temp = {}
        temp["channel_name"] = r.channel_name
        temp["user_name"] = r.user_name
        temp["public_ip_addr"] = r.remote_ip
        temp["nick_name"] = r.nick_name
        data.append(temp)
    return data


def clean_expired_user_cache(session: Session):
    session.query(ChatUserCaches).where(
        ChatUserCaches.update_time < (datetime.now() - timedelta(minutes=5))
    ).delete()
    session.flush()


def clean_expired_channel_cache(session: Session):
    session.query(ChatChannelCaches).where(
        ChatChannelCaches.update_time < (datetime.now() - timedelta(minutes=5))
    ).delete()
    session.flush()


def clean_expired_channel_user_cache(session: Session):
    session.query(ChatChannelUserCaches).where(
        ChatChannelUserCaches.update_time < (datetime.now() - timedelta(minutes=5))
    ).delete()
    session.flush()


def _flush_chat_database():
    """
    be caution with this function
    this function will remove all datatable for chat
    """
    with Session(get_engine()) as session:
        session.query(ChatChannelUserCaches).delete()
        session.query(ChatUserCaches).delete()
        session.query(ChatChannelCaches).delete()
        session.commit()


if __name__ == "__main__":
    _flush_chat_database()
    #
    #     result = (
    #         session.query(ChatUserCaches)
    #         .where(ChatUserCaches.nick_name == "172.19.0.5:52986")
    #         .first()
    #     )
    #     result.nick_name = "changed"
    #     session.commit()


def least_loaded_relay(session: Session):
    from backends.library.database.pg_orm import RelayServerCaches

    return (
        session.query(RelayServerCaches)
        .order_by(RelayServerCaches.client_count, RelayServerCaches.server_id)
        .first()
    )


def active_profile(session: Session, profile_id):
    from backends.library.database.pg_orm import Profiles, Users

    return (
        session.query(Profiles)
        .join(Users)
        .filter(
            Profiles.id == profile_id,
            Users.deleted.is_(False),
            Users.banned.is_(False),
        )
        .first()
    )


def lock_channel(session: Session, name):
    from backends.library.database.pg_orm import ChatChannelCaches

    return (
        session.query(ChatChannelCaches)
        .filter_by(channel_name=name)
        .with_for_update()
        .one_or_none()
    )


def stage_user(session: Session, user: ChatUserCaches) -> None:
    session.add(user)


def flush_changes(session: Session) -> None:
    session.flush()


def flush_nick(session: Session, old: str, new: str) -> None:
    # The primary key arbitrates concurrent reservations.
    try:
        session.flush()
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", getattr(exc.orig, "pgcode", None)) != "23505":
            raise
        raise NickNameInUseException(old, new, "Nickname in use") from exc
