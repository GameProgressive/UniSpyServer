from typing import TYPE_CHECKING, cast

from sqlalchemy import Column
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    Friendlist,
    Profiles,
    SubProfiles,
    Users,
)
from backends.services import game_auth
from core.contracts.presence_search_player.results import (
    SearchResultData,
)


def verify_email(email: str, session: Session):
    assert isinstance(email, str)

    count = session.query(Users).where(Users.email == email).count()
    return count == 1


def has_account_grant(email: str, password: str, session: Session):
    assert isinstance(email, str)
    assert isinstance(password, str)
    if not game_auth.allows_password(password):
        return False

    result = (
        session.query(Users)
        .where(Users.email == email, Users.account_grant == password)
        .count()
    )
    return result == 1


def get_profile_id(
    email: str, password: str, nick_name: str, partner_id: int, session: Session
) -> int | None:
    if not game_auth.allows_password(password):
        return None
    result = (
        session.query(Profiles.id)
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            Users.email == email,
            Users.account_grant == password,
            Profiles.nick == nick_name,
            SubProfiles.partner_id == partner_id,
        )
        .first()
    )
    if result is not None:
        result = result[0]
        assert isinstance(result, int)
    return result


def add_user(user: Users, session: Session):
    session.add(user)
    session.flush()


def add_profile(profile: Profiles, session: Session):
    session.add(profile)
    session.flush()


def add_sub_profile(subprofile: SubProfiles, session: Session):
    session.add(subprofile)
    session.flush()


def update_user(user: Users, session: Session):
    session.merge(user)
    session.flush()


def update_profile(profile: Profiles, session: Session):
    session.merge(profile)
    session.flush()


def update_subprofile(subprofile: SubProfiles, session: Session):
    session.merge(subprofile)
    session.flush()


def get_user(email: str, session: Session) -> Users | None:
    assert isinstance(email, str)

    result = session.query(Users).where(Users.email == email).first()
    return result


def get_profile(user_id: int, nick_name: str, session: Session) -> Profiles | None:
    assert isinstance(user_id, int)
    assert isinstance(nick_name, str)

    result = (
        session.query(Profiles)
        .where(Profiles.user_id == user_id, Profiles.nick == nick_name)
        .first()
    )
    return result


def get_sub_profile(
    profile_id: int, namespace_id: int, product_id: int, session: Session
) -> SubProfiles | None:
    assert isinstance(profile_id, int)
    assert isinstance(namespace_id, int)
    assert isinstance(product_id, int)

    result = (
        session.query(SubProfiles)
        .where(
            SubProfiles.profile_id == profile_id,
            SubProfiles.namespace_id == namespace_id,
            SubProfiles.product_id == product_id,
        )
        .first()
    )
    return result


def get_nick_and_unique_nick_list(
    email: str, password: str, namespace_id: int, session: Session
) -> list[tuple[str, str]]:
    """
    return [(nick, uniquenick)]
    """

    if not game_auth.allows_password(password):
        return []
    result = (
        session.query(Profiles.nick, SubProfiles.unique_nick)
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            Users.email == email,
            Users.account_grant == password,
            SubProfiles.namespace_id == namespace_id,
        )
        .all()
    )
    assert isinstance(result, list)
    data = []
    for r in result:
        # convert to tuple
        data.append(tuple(r))
    return data


def get_friend_info_list(
    profile_id: int, namespace_id: int, game_name: str, session: Session
) -> list:
    """
    return [(profileid, nick, uniquenick, lastname, firstname, userid, email)]
    """

    result = (
        session.query(
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            Users.id,
            Users.email,
        )
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .join(Friendlist, Profiles.id == Friendlist.profile_id)
        # todo check whether friends table join is correct
        .where(
            Friendlist.profile_id == profile_id,
            SubProfiles.namespace_id == namespace_id,
            SubProfiles.game_name == game_name,
        )
        .all()
    )
    return result


def get_matched_profile_info_list(
    profile_ids: list[int], namespace_id: int, session: Session
) -> list[tuple[int, str]]:
    """
    return [(profileid,uniquenick)]

    """
    if TYPE_CHECKING:
        assert isinstance(SubProfiles.profile_id, Column)
        assert isinstance(SubProfiles.unique_nick, Column)
        assert isinstance(SubProfiles.namespace_id, Column)

    result = (
        session.query(SubProfiles.profile_id, SubProfiles.unique_nick)
        .where(
            SubProfiles.profile_id.in_(profile_ids),
            SubProfiles.namespace_id == namespace_id,
        )
        .all()
    )
    data = []
    for r in result:
        data.append(tuple(r))
    return data


def get_matched_info_by_nick(nick_name: str, session: Session) -> list[dict]:
    result = (
        session.query(
            Users.email,
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            SubProfiles.namespace_id,
            Profiles.extra_info,
        )
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(Profiles.nick == nick_name)
        .all()
    )
    temp: list[dict] = []
    for email, profile_id, nick, uniquenick, namespace_id, extra_info in result:
        if TYPE_CHECKING:
            extra_info = cast(dict, extra_info)
        firstname = extra_info.get("firstname", "")
        lastname = extra_info.get("lastname", "")
        t = {
            "profile_id": profile_id,
            "nick": nick,
            "uniquenick": uniquenick,
            "email": email,
            "namespace_id": namespace_id,
            "firstname": firstname,
            "lastname": lastname,
        }
        temp.append(t)

    return temp


def get_matched_info_by_email(email: str, session: Session) -> list[dict]:
    result = (
        session.query(
            Users.email,
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            SubProfiles.namespace_id,
            Profiles.extra_info,
        )
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(Users.email == email)
        .all()
    )
    temp: list[dict] = []
    for email_r, profile_id, nick, uniquenick, namespace_id, extra_info in result:
        if TYPE_CHECKING:
            extra_info = cast(dict, extra_info)
        firstname = extra_info.get("firstname", "")
        lastname = extra_info.get("lastname", "")
        t = {
            "profile_id": profile_id,
            "nick": nick,
            "uniquenick": uniquenick,
            "email": email_r,
            "namespace_id": namespace_id,
            "firstname": firstname,
            "lastname": lastname,
        }
        temp.append(t)
    return temp


def get_matched_info_by_nick_and_email(
    nick_name: str, email: str, session: Session
) -> list[dict]:
    result = (
        session.query(
            Users.email,
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            SubProfiles.namespace_id,
            Profiles.extra_info,
        )
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(Users.email == email, Profiles.nick == nick_name)
        .all()
    )
    data: list[dict] = []
    for email_r, profile_id, nick, uniquenick, namespace_id, extra_info in result:
        if TYPE_CHECKING:
            extra_info = cast(dict, extra_info)
        firstname = extra_info.get("firstname", "")
        lastname = extra_info.get("lastname", "")
        t = {
            "profile_id": profile_id,
            "nick": nick,
            "uniquenick": uniquenick,
            "email": email_r,
            "namespace_id": namespace_id,
            "firstname": firstname,
            "lastname": lastname,
        }
        data.append(t)
    return data


def get_matched_info_by_uniquenick_and_namespaceid(
    unique_nick: str, namespace_id: int, session: Session
) -> list[dict]:
    result = (
        session.query(
            Users.email,
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            SubProfiles.namespace_id,
            Profiles.extra_info,
        )
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            SubProfiles.unique_nick == unique_nick,
            SubProfiles.namespace_id == namespace_id,
        )
        .all()
    )
    data: list[dict] = []
    for email, profile_id, nick, uniquenick, namespace_id_r, extra_info in result:
        if TYPE_CHECKING:
            extra_info = cast(dict, extra_info)
        firstname = extra_info.get("firstname", "")
        lastname = extra_info.get("lastname", "")
        t = {
            "profile_id": profile_id,
            "nick": nick,
            "uniquenick": uniquenick,
            "email": email,
            "namespace_id": namespace_id_r,
            "firstname": firstname,
            "lastname": lastname,
        }
        data.append(t)

    return data


def get_matched_info_by_uniquenick_and_namespaceids(
    unique_nick: str, namespace_ids: list[int], session: Session
) -> list[SearchResultData]:
    result = (
        session.query(
            Users.email,
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            SubProfiles.namespace_id,
            Profiles.extra_info,
        )
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            SubProfiles.unique_nick == unique_nick,
            SubProfiles.namespace_id.in_(namespace_ids),
        )
        .all()
    )
    data: list[SearchResultData] = []
    for email, profile_id, nick, uniquenick, namespace_id, extra_info in result:
        if TYPE_CHECKING:
            extra_info = cast(dict, extra_info)
        firstname = extra_info.get("firstname", "")
        lastname = extra_info.get("lastname", "")
        t = SearchResultData(
            profile_id=profile_id,
            nick=nick,
            uniquenick=uniquenick,
            email=email,
            namespace_id=namespace_id,
            firstname=firstname,
            lastname=lastname,
        )

        data.append(t)

    return data


def is_uniquenick_exist(
    unique_nick: str, namespace_id: int, game_name: str, session: Session
) -> bool:
    result = (
        session.query(Profiles)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            SubProfiles.unique_nick == unique_nick,
            SubProfiles.game_name == game_name,
            SubProfiles.namespace_id == namespace_id,
        )
        .count()
    )

    return result != 0


def is_email_exist(email: str, session: Session) -> bool:
    if TYPE_CHECKING:
        Users.id = cast(Column, Users.id)
        Users.email = cast(Column, Users.email)

    result = session.query(Users.id).where(Users.email == email).count()
    # According to game <FSW> partnerid is not nessesary
    return result != 0


def insert(session: Session, record: object) -> None:
    session.add(record)
    session.flush()


def shared_profile(email, nick, partner_id, session):
    from backends.services.client_sessions import gamespy_account

    return (
        session.query(Profiles.id)
        .join(Users, Profiles.user_id == Users.id)
        .join(SubProfiles, Profiles.id == SubProfiles.profile_id)
        .where(
            gamespy_account(Users.id),
            Users.email == email,
            Users.banned.is_(False),
            Users.deleted.is_(False),
            Profiles.nick == nick,
            SubProfiles.partner_id == partner_id,
        )
        .scalar()
    )
