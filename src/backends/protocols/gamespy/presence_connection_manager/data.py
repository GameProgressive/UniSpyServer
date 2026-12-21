from datetime import datetime
from time import time
from typing import TYPE_CHECKING, cast

import sqlalchemy as sa
from sqlalchemy import and_, or_

# region General
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Session

import backends.protocols.gamespy.presence_search_player.data as psp
from frontends.verification import operations
from backends.library.database.pg_orm import (
    Blacklist,
    Friendlist,
    FriendRequest,
    Profiles,
    SubProfiles,
    Users,
)
from backends.protocols.gamespy.partner import local_accounts
from core.contracts.presence_connection_manager.enums import (
    GPStatusCode,
    LoginStatus,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageFriendAddResult,
    GetProfileData,
    LoginData,
)
from core.contracts.presence_connection_manager.social import BuddyEvent
from core.contracts.presence_search_player.exceptions import (
    GPAddBuddyException,
    GPDatabaseException,
    GPException,
    GPStatusException,
    GPUpdateProfileException,
)


def is_email_exist(email: str, session: Session):
    return psp.is_email_exist(email, session)


def update_online_time(ip: str, port: int, session: Session):
    result = session.query(Users).where(Users.last_ip == sa.cast(ip, INET)).first()
    if result is None:
        return False
    result.last_online = datetime.now()
    session.flush()


def get_blocked_profile_id_list(
    profile_id: int, namespace_id: int, session: Session
) -> list[int]:
    return get_block_list(profile_id, namespace_id, session)


def get_friend_profile_id_list(
    profile_id: int, namespace_id: int, session: Session
) -> list[int]:
    return get_buddy_list(profile_id, namespace_id, session)


# region Profile


def get_subprofile_by_id(subprofile_id: int, session: Session) -> SubProfiles:
    result = session.query(SubProfiles).where(SubProfiles.id == subprofile_id).first()
    if not result:
        raise GPDatabaseException("Subprofile not found by subprofile id")
    return result


def get_profile_infos(
    profile_id: int, subprofile_id: int, session: Session
) -> GetProfileData:
    """
    Retrieve profile information based on profile_id and namespace_id.

    Args:
        profile_id (int): The ID of the profile to retrieve information for.
        namespace_id (int): The ID of the namespace to filter the sub-profiles.

    Returns:
        tuple: A tuple containing the profile information, sub-profile information, and user information.
    """
    result = (
        session.query(Users, Profiles, SubProfiles)
        .join(SubProfiles)
        .join(Users)
        .where(SubProfiles.id == subprofile_id)
        .first()
    )
    if result is None:
        raise GPException("no profile found")

    if TYPE_CHECKING:
        result = cast(tuple[Users, Profiles, SubProfiles], result)
    user, profile, subprofile = result

    assert subprofile.unique_nick is not None
    data = GetProfileData(
        nick=profile.nick,
        profile_id=profile.id,
        unique_nick=subprofile.unique_nick,
        email=user.email,
        extra_infos=profile.extra_info,
    )

    return data


def get_user_info_list(
    email: str, nick_name: str, session: Session
) -> list[tuple[int, int, int]]:
    """
    Retrieve the user information list based on the provided email and nickname.

    Args:
        email (str): The email address of the user to search for.
        nick_name (str): The nickname of the user to search for.

    Returns:
        List[Tuple[int, int, int]]: A list of tuples containing the userid, profileid, and subprofileid
        of users that match the provided email and nickname in the database.
    """
    result = (
        session.query(Users.id, Profiles.id, SubProfiles.id)
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(Users.email == email, Profiles.nick == nick_name)
        .all()
    )
    if TYPE_CHECKING:
        result = cast(list[tuple[int, int, int]], result)
    return result


def get_user_info(
    unique_nick: str, namespace_id: int, session: Session
) -> tuple[int, int, int]:
    result = (
        session.query(Users.id, Profiles.id, SubProfiles.id)
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            SubProfiles.unique_nick == unique_nick,
            SubProfiles.namespace_id == namespace_id,
        )
        .first()
    )
    if TYPE_CHECKING:
        result = cast(tuple[int, int, int], result)
    return result


_login_infos = [
    Users.id,
    Profiles.id,
    SubProfiles.id,
    Profiles.nick,
    Users.email,
    SubProfiles.unique_nick,
    Users.password,
    Users.email_verified,
    Users.banned,
    SubProfiles.namespace_id,
]


def get_user_infos_by_uniquenick_namespace_id(
    unique_nick: str, namespace_id: int, session: Session
) -> LoginData | None:
    result = (
        session.query(*_login_infos)
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            SubProfiles.unique_nick == unique_nick,
            SubProfiles.namespace_id == namespace_id,
            Users.deleted.is_(False),
            local_accounts(),
        )
        .first()
    )

    if result is None:
        return None

    login = LoginData(
        user_id=result[0],
        profile_id=result[1],
        subprofile_id=result[2],
        nick=result[3],
        email=result[4],
        unique_nick=result[5],
        password_hash=result[6],
        email_verified_flag=result[7],
        banned_flag=result[8],
        namespace_id=result[9],
    )
    return login


def get_user_infos_by_nick_email(
    nick: str, email: str, session: Session
) -> LoginData | None:
    result = (
        session.query(*_login_infos)
        .join(Users)
        .join(SubProfiles)
        .where(
            Users.email == email,
            Profiles.nick == nick,
            Users.deleted.is_(False),
            local_accounts(),
        )
        .first()
    )
    if result is None:
        return None

    login = LoginData(
        user_id=result[0],
        profile_id=result[1],
        subprofile_id=result[2],
        nick=result[3],
        email=result[4],
        unique_nick=result[5],
        password_hash=result[6],
        email_verified_flag=result[7],
        banned_flag=result[8],
        namespace_id=result[9],
    )
    return login


def update_online_status(subprofile_id: int, status: LoginStatus, session: Session):
    result = (
        session.query(Users, Profiles, SubProfiles)
        .join(Profiles, Users.id == Profiles.user_id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(SubProfiles.id == subprofile_id)
        .first()
    )

    if result is None:
        return
    user, profile, _ = result.tuple()
    user.last_online = datetime.now()
    if status == LoginStatus.DISCONNECTED:
        profile.status = GPStatusCode.OFFLINE
    elif status == LoginStatus.COMPLETED:
        profile.status = GPStatusCode.ONLINE
        profile.status_string = "Online"
        profile.extra_info = {**(profile.extra_info or {}), "locstring": ""}
    session.flush()


def get_block_list(profile_id: int, namespace_id: int, session: Session) -> list[int]:
    result = (
        session.query(Blacklist.target_id)
        .where(
            Blacklist.namespace_id == namespace_id,
            Blacklist.profile_id == profile_id,
        )
        .all()
    )
    return [row[0] for row in result]


def get_buddy_list(profile_id: int, namespace_id: int, session: Session) -> list[int]:
    result = (
        session.query(Friendlist.target_id)
        .where(
            Friendlist.profile_id == profile_id, Friendlist.namespace_id == namespace_id
        )
        .all()
    )

    return [row[0] for row in result]


def blocked_ids(profile: int, namespace: int, session: Session) -> set[int]:
    rows = session.query(Blacklist).where(
        Blacklist.namespace_id == namespace,
        or_(Blacklist.profile_id == profile, Blacklist.target_id == profile),
    )
    return {
        row.target_id if row.profile_id == profile else row.profile_id for row in rows
    }


def lock_pair(actor: SubProfiles, target: int, session: Session) -> None:
    # Use the same lock order for reciprocal requests, approval and blocking.
    pair = (
        session.query(Profiles.id)
        .where(Profiles.id.in_([actor.profile_id, target]))
        .order_by(Profiles.id)
        .with_for_update()
        .all()
    )
    if len(pair) != 2:
        raise GPAddBuddyException("Invalid buddy profile")


def add_block(subprofile_id: int, target_id: int, session: Session) -> bool:
    actor = get_subprofile_by_id(subprofile_id, session)
    lock_pair(actor, target_id, session)
    pid, ns = actor.profile_id, actor.namespace_id
    if target_id in get_block_list(pid, ns, session):
        return False
    session.add(Blacklist(profile_id=pid, target_id=target_id, namespace_id=ns))
    session.query(FriendRequest).where(
        FriendRequest.namespace_id == ns,
        or_(
            and_(
                FriendRequest.sender_profile_id == pid,
                FriendRequest.receiver_profile_id == target_id,
            ),
            and_(
                FriendRequest.sender_profile_id == target_id,
                FriendRequest.receiver_profile_id == pid,
            ),
        ),
    ).delete()
    session.flush()
    return True


def remove_block(subprofile_id: int, target_profile_id: int, session: Session) -> bool:
    actor = get_subprofile_by_id(subprofile_id, session)
    lock_pair(actor, target_profile_id, session)
    return bool(
        session.query(Blacklist)
        .filter_by(
            profile_id=actor.profile_id,
            target_id=target_profile_id,
            namespace_id=actor.namespace_id,
        )
        .delete()
    )


def _request_fields(row: FriendRequest):
    return (
        row.sender_profile_id,
        row.receiver_profile_id,
        row.id,
        row.update_time.isoformat(),
    )


def request_signature(row: FriendRequest) -> str:
    return operations.buddy_signatures([_request_fields(row)])[0]


def add_buddy(
    sender_subprofile_id: int, receiver_profile_id: int, reason: str, session: Session
) -> FriendRequest:
    actor = get_subprofile_by_id(sender_subprofile_id, session)
    lock_pair(actor, receiver_profile_id, session)
    pid, ns = actor.profile_id, actor.namespace_id
    if receiver_profile_id in blocked_ids(
        pid, ns, session
    ) or receiver_profile_id in get_buddy_list(pid, ns, session):
        raise GPAddBuddyException("Buddy unavailable")
    row = (
        session.query(FriendRequest)
        .filter_by(
            sender_profile_id=pid,
            receiver_profile_id=receiver_profile_id,
            namespace_id=ns,
        )
        .first()
    )
    if row is None:
        row = FriendRequest(
            sender_profile_id=pid,
            receiver_profile_id=receiver_profile_id,
            namespace_id=ns,
        )
        session.add(row)
    row.reason = (
        "".join(ch if ch.isprintable() and ch not in "|\\" else " " for ch in reason)
        .encode()[:1024]
        .decode(errors="ignore")
    )
    row.update_time = datetime.now()
    session.flush()
    return row


def get_friend_add_info(
    profile_id: int, namespace_id: int, session: Session
) -> list[BuddyMessageFriendAddResult.BuddyMessageFriendAddData]:
    blocked = blocked_ids(profile_id, namespace_id, session)
    pending = (
        session.query(FriendRequest)
        .filter_by(receiver_profile_id=profile_id, namespace_id=namespace_id)
        .order_by(FriendRequest.id)
    )
    visible = [row for row in pending if row.sender_profile_id not in blocked]
    if not visible:
        return []
    signatures = operations.buddy_signatures([_request_fields(row) for row in visible])
    return [
        BuddyMessageFriendAddResult.BuddyMessageFriendAddData(
            from_profile_id=row.sender_profile_id,
            date=row.update_time,
            message=row.reason,
            signature=signature,
        )
        for row, signature in zip(visible, signatures, strict=True)
    ]


def set_friendship_bidirectional(
    recipient_subprofile_id: int,
    sender_profile_id: int,
    signature: str,
    session: Session,
) -> None:
    actor = get_subprofile_by_id(recipient_subprofile_id, session)
    lock_pair(actor, sender_profile_id, session)
    pid, ns = actor.profile_id, actor.namespace_id
    row = (
        session.query(FriendRequest)
        .filter_by(
            sender_profile_id=sender_profile_id,
            receiver_profile_id=pid,
            namespace_id=ns,
        )
        .with_for_update()
        .first()
    )
    if (
        row is None
        or sender_profile_id in blocked_ids(pid, ns, session)
        or operations.buddy_verify(_request_fields(row), signature) is not True
    ):
        raise GPAddBuddyException("Invalid friend request")
    for source, target in ((pid, sender_profile_id), (sender_profile_id, pid)):
        if target not in get_buddy_list(source, ns, session):
            session.add(
                Friendlist(profile_id=source, target_id=target, namespace_id=ns)
            )
        session.query(FriendRequest).filter_by(
            namespace_id=ns, sender_profile_id=source, receiver_profile_id=target
        ).delete()
    session.flush()


def status_events(
    profile_id: int,
    namespace: int,
    snapshot: bool,
    session: Session,
    *,
    peer: int | None = None,
    hidden: bool = False,
) -> list[BuddyEvent]:
    peers = set(get_buddy_list(profile_id, namespace, session))
    if peer is not None:
        peers.intersection_update({peer})
    if not hidden:
        peers -= blocked_ids(profile_id, namespace, session)
    if not peers:
        return []
    sources = peers if snapshot else {profile_id}
    events = []
    for profile in session.query(Profiles).where(Profiles.id.in_(sources)):
        state = GPStatusCode.OFFLINE if hidden else profile.status
        label = profile.status_string if state else "Offline"
        location = (profile.extra_info or {}).get("locstring", "") if state else ""
        events.append(
            BuddyEvent(
                operation_id=0,
                namespace=namespace,
                sender_id=profile.id,
                recipients=[profile_id] if snapshot else sorted(peers),
                timestamp=int(time()),
                kind=100,
                state=state,
                message=label,
                location=location,
                status={},
            )
        )
    return events


def pair_status(
    pid: int, peer: int, namespace: int, session: Session, *, hidden: bool = False
) -> list[BuddyEvent]:
    return [
        event
        for source, target in ((pid, peer), (peer, pid))
        for event in status_events(
            source, namespace, False, session, peer=target, hidden=hidden
        )
    ]


def update_friend_info(
    target_id: int, profile_id: int, namespace_id: int, session: Session
):
    result = (
        session.query(Friendlist)
        .where(
            Friendlist.target_id == target_id,
            Friendlist.namespace_id == namespace_id,
            Friendlist.profile_id == profile_id,
        )
        .count()
    )
    f = Friendlist(
        target_id=target_id, namespace_id=namespace_id, profile_id=profile_id
    )

    if result == 0:
        session.add(f)
        session.flush()


def add_nick_name(profile_id: int, old_nick: str, new_nick: str, session: Session):
    assert isinstance(profile_id, int)
    assert isinstance(old_nick, str)
    assert isinstance(new_nick, str)

    result = (
        session.query(Profiles)
        .where(Profiles.id == profile_id, Profiles.nick == old_nick)
        .first()
    )

    if result is None:
        raise GPDatabaseException("No user infomation found in database.")

    result.nick = new_nick
    session.flush()


# def update_profile_info(profile: Profiles):
#     session.add(profile)
#     session.commit()


def update_unique_nick(subprofile_id: int, unique_nick: str, session: Session):
    result = session.query(SubProfiles).where(SubProfiles.id == subprofile_id).first()
    if result is None:
        raise GPDatabaseException("user not existed")
    result.unique_nick = unique_nick
    session.flush()


def update_subprofile_info(subprofile: SubProfiles, session: Session):
    session.add(subprofile)
    session.flush()


def get_status(subprofile_id: int, session: Session) -> dict:
    result = (
        session.query(Profiles)
        .join(SubProfiles)
        .where(SubProfiles.id == subprofile_id)
        .first()
    )
    if result is None:
        raise GPStatusException("No profile found with the provided subprofile id")

    if TYPE_CHECKING:
        assert isinstance(result.status_string, str)
        assert isinstance(result.status, GPStatusCode)
    data = {
        "status_string": result.status_string,
        "location_string": result.extra_info.get("locstring", ""),
        "current_status": result.status,
    }
    return data


def update_status(
    subprofile_id: int,
    current_status: GPStatusCode,
    location_string: str,
    status_string: str,
    session: Session,
):

    result = (
        session.query(Profiles)
        .join(SubProfiles)
        .where(SubProfiles.id == subprofile_id)
        .first()
    )
    if result is None:
        raise GPStatusException("No profile found with the provided subprofile id")

    result.status_string = status_string
    result.status = current_status
    assert isinstance(result.extra_info, dict)
    result.extra_info = {**result.extra_info, "locstring": location_string}

    session.flush()


def update_new_nick(subprofile_id: int, old_nick: str, new_nick: str, session: Session):
    result = (
        session.query(Profiles)
        .join(SubProfiles)
        .where(SubProfiles.id == subprofile_id)
        .first()
    )
    if result is None:
        raise GPUpdateProfileException()

    if result.nick == old_nick and result.nick != new_nick:
        result.nick = new_nick
    session.flush()


def update_cdkey(subprofile_id: int, cdkey: str, session: Session):
    subprofile = get_subprofile_by_id(subprofile_id, session)
    if subprofile is None:
        raise GPDatabaseException("no subprofile found with subprofile id")

    subprofile.cd_key_enc = cdkey

    session.flush()


def update_uniquenick(subprofile_id: int, uniquenick: str, session: Session):
    subprofile = get_subprofile_by_id(subprofile_id, session)
    subprofile.unique_nick = uniquenick
    session.flush()


# if __name__ == "__main__":
#     result = get_block_list(1, 1)
