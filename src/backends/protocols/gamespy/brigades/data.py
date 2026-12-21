"""Transactional brigade state. All authority comes from the authenticated actor."""

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy import Row
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.gamespy import Profiles, Users
from backends.library.database.protocols.gamespy import (
    GamespyBrigadesGroups,
    GamespyBrigadesHistory,
    GamespyBrigadesMembers,
    GamespyBrigadesMessages,
    GamespyBrigadesRoles,
)

from .soap import Rejected, number, string

ENTITLEMENTS = (
    "InviteMember",
    "RemoveMember",
    "BanMember",
    "ApproveJoin",
    "EditBrigade",
    "UpdateRole",
    "SendMessage",
    "UpdateLogo",
)
ACTIVE, INACTIVE, INVITED, REQUESTED, LEADER, KICKED, BLOCKED = 1, 2, 4, 8, 16, 32, 64


def _group(row: Row) -> dict:
    return {
        "GameID": row.game_id,
        "BrigadeID": row.brigade_id,
        "Name": row.name,
        "Tag": row.tag,
        "Url": row.url,
        "CreatorProfileID": row.creator_id,
        "LeaderProfileID": row.leader_id,
        "RecruitingType": row.recruiting,
        "MotD": row.motd,
        "Disbanded": bool(row.disbanded_at),
        "DisbandDate": row.disbanded_at or "",
        "CreatedDate": row.created_at,
        "Logos": {"Count": 0},
    }


def _member(row: Row) -> dict:
    return {
        "BrigadeMemberID": row.member_id,
        "BrigadeID": row.brigade_id,
        "ProfileID": row.profile_id,
        "Description": "",
        "DateAdded": row.added_at,
        "Status": row.status,
        "Title": row.title,
        "RoleID": row.role_id,
        "EmailOptIn": 0,
        "IsLeader": bool(row.status & LEADER),
    }


class Store:
    def __init__(self, db: Session, game: int, actor: int):
        self.db = db
        self.game = game
        self.actor = actor
        self.bid = 0

    def run(self, statement, **kw):
        return self.db.execute(
            statement, {"game": self.game, "actor": self.actor, "bid": self.bid, **kw}
        )

    def group(self, bid: int) -> Row:
        self.bid = bid
        row = self.run(
            sa.select(
                GamespyBrigadesGroups.brigade_id,
                GamespyBrigadesGroups.game_id,
                GamespyBrigadesGroups.name,
                GamespyBrigadesGroups.tag,
                GamespyBrigadesGroups.url,
                GamespyBrigadesGroups.creator_id,
                GamespyBrigadesGroups.leader_id,
                GamespyBrigadesGroups.recruiting,
                GamespyBrigadesGroups.motd,
                GamespyBrigadesGroups.created_at,
                GamespyBrigadesGroups.disbanded_at,
            )
            .select_from(GamespyBrigadesGroups)
            .where(
                sa.and_(
                    (GamespyBrigadesGroups.brigade_id == sa.bindparam("bid")),
                    (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                    GamespyBrigadesGroups.disbanded_at.is_(None),
                )
            )
        ).first()
        if not row:
            raise Rejected("object_not_found")
        return row

    def nickname(self, profile: int) -> str:
        return (
            self.run(
                sa.select(Profiles.nick)
                .select_from(sa.join(Profiles, Users, (Users.id == Profiles.user_id)))
                .where(
                    sa.and_(
                        (Profiles.id == sa.bindparam("id")),
                        sa.not_(Users.deleted),
                        sa.not_(Users.banned),
                    )
                ),
                id=profile,
            ).scalar()
            or ""
        )

    def record(
        self,
        action: str,
        target: int = 0,
        *,
        notes: str = "",
        access: int = 7,
        match: int = 0,
        actor_name: str = "",
        target_name: str = "",
    ):
        self.run(
            pg.insert(GamespyBrigadesHistory)
            .values(
                {
                    "brigade_id": sa.bindparam("bid"),
                    "actor_id": sa.bindparam("actor"),
                    "target_id": sa.bindparam("target"),
                    "access_level": sa.bindparam("access"),
                    "action": sa.bindparam("action"),
                    "notes": sa.bindparam("notes"),
                    "actor_name": sa.bindparam("source"),
                    "target_name": sa.bindparam("name"),
                    "match_id": sa.bindparam("match"),
                }
            )
            .execution_options(dml_strategy="orm"),
            target=target,
            access=access,
            action=action,
            notes=notes,
            source=actor_name or self.nickname(self.actor),
            name=target_name or (self.nickname(target) if target else ""),
            match=match,
        )

    def history(self, node: dict, match: bool) -> list[dict]:
        target = number(node, "TargetProfileID", 0)
        level = number(node, "BrigadeHistoryEntryType", 31)
        reference = number(node, "MatchID") if match else 0
        if match and not reference:
            raise Rejected("match_not_found")
        rows = self.run(
            sa.select(
                GamespyBrigadesHistory.entry_id,
                GamespyBrigadesHistory.brigade_id,
                GamespyBrigadesHistory.actor_id,
                GamespyBrigadesHistory.target_id,
                GamespyBrigadesHistory.access_level,
                GamespyBrigadesHistory.action,
                GamespyBrigadesHistory.notes,
                GamespyBrigadesHistory.actor_name,
                GamespyBrigadesHistory.target_name,
                GamespyBrigadesHistory.match_id,
                GamespyBrigadesHistory.created_at,
            )
            .select_from(
                sa.join(
                    sa.join(
                        GamespyBrigadesHistory,
                        GamespyBrigadesGroups,
                        (
                            GamespyBrigadesHistory.brigade_id
                            == GamespyBrigadesGroups.brigade_id
                        ),
                    ),
                    GamespyBrigadesMembers,
                    sa.and_(
                        (
                            GamespyBrigadesMembers.brigade_id
                            == GamespyBrigadesGroups.brigade_id
                        ),
                        (GamespyBrigadesMembers.profile_id == sa.bindparam("actor")),
                    ),
                    isouter=True,
                )
            )
            .where(
                sa.and_(
                    (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                    GamespyBrigadesGroups.disbanded_at.is_(None),
                    sa.or_(
                        sa.and_(
                            (sa.bindparam("ref") > sa.literal(0)),
                            (GamespyBrigadesHistory.match_id == sa.bindparam("ref")),
                        ),
                        sa.and_(
                            (sa.bindparam("ref") == sa.literal(0)),
                            (GamespyBrigadesGroups.brigade_id == sa.bindparam("bid")),
                        ),
                    ),
                    sa.or_(
                        (sa.bindparam("target") == sa.literal(0)),
                        (GamespyBrigadesHistory.target_id == sa.bindparam("target")),
                    ),
                    (
                        GamespyBrigadesHistory.access_level.op("&")(
                            sa.bindparam("level")
                        )
                        != sa.literal(0)
                    ),
                    (
                        GamespyBrigadesHistory.access_level.op("&")(
                            sa.case(
                                (
                                    (
                                        GamespyBrigadesGroups.leader_id
                                        == sa.bindparam("actor")
                                    ),
                                    sa.literal(14),
                                ),
                                (
                                    (
                                        GamespyBrigadesMembers.status.op("&")(
                                            sa.literal(1)
                                        )
                                        != sa.literal(0)
                                    ),
                                    sa.literal(12),
                                ),
                                else_=sa.literal(8),
                            )
                        )
                        != sa.literal(0)
                    ),
                )
            )
            .order_by(GamespyBrigadesHistory.entry_id)
            .limit(sa.literal(512)),
            ref=reference,
            target=target,
            level=level,
        ).all()
        if not rows:
            raise Rejected("match_not_found" if match else "object_not_found")
        return [
            {
                "HistoryEntryID": r.entry_id,
                "BrigadeID": r.brigade_id,
                "InstigatingProfileID": r.actor_id,
                "TargetProfileID": r.target_id,
                "EntryType": "Match" if r.match_id else r.access_level,
                "Action": r.action,
                "Notes": r.notes,
                "DateCreated": r.created_at,
                "SourceProfileNickname": r.actor_name,
                "TargetProfileNickname": r.target_name,
                "ReferenceID": r.match_id,
            }
            for r in rows
        ]

    def membership(self, profile: int):
        return self.run(
            sa.select(
                GamespyBrigadesMembers.member_id,
                GamespyBrigadesMembers.brigade_id,
                GamespyBrigadesMembers.role_id,
                GamespyBrigadesMembers.profile_id,
                GamespyBrigadesMembers.nickname,
                GamespyBrigadesMembers.title,
                GamespyBrigadesMembers.status,
                GamespyBrigadesMembers.added_at,
                GamespyBrigadesRoles.entitlements,
            )
            .select_from(
                sa.join(
                    GamespyBrigadesMembers,
                    GamespyBrigadesRoles,
                    sa.and_(
                        GamespyBrigadesMembers.brigade_id
                        == GamespyBrigadesRoles.brigade_id,
                        GamespyBrigadesMembers.role_id == GamespyBrigadesRoles.role_id,
                    ),
                )
            )
            .where(
                sa.and_(
                    (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                    (GamespyBrigadesMembers.profile_id == sa.bindparam("id")),
                )
            ),
            id=profile,
        ).first()

    def require(self, permission: int):
        member = self.membership(self.actor)
        if not member or not member.status & ACTIVE:
            raise Rejected("requestor_is_not_active_in_the_brigade")
        if permission not in member.entitlements:
            raise Rejected("no_permission_for_action")
        return member

    def _available(self, profile: int):
        existing = self.run(
            sa.select(sa.literal(1))
            .select_from(
                sa.join(
                    GamespyBrigadesMembers,
                    GamespyBrigadesGroups,
                    GamespyBrigadesMembers.brigade_id
                    == GamespyBrigadesGroups.brigade_id,
                )
            )
            .where(
                sa.and_(
                    (GamespyBrigadesMembers.profile_id == sa.bindparam("profile")),
                    (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                    GamespyBrigadesGroups.disbanded_at.is_(None),
                    (GamespyBrigadesMembers.brigade_id != sa.bindparam("bid")),
                    (
                        GamespyBrigadesMembers.status.op("&")(sa.literal(13))
                        != sa.literal(0)
                    ),
                )
            )
            .limit(sa.literal(1)),
            profile=profile,
        ).scalar()
        if existing:
            raise Rejected("maximum_brigade_memberships_reached")

    def _default(self) -> int:
        return (
            self.run(
                sa.select(GamespyBrigadesRoles.role_id)
                .select_from(GamespyBrigadesRoles)
                .where(
                    sa.and_(
                        (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                        GamespyBrigadesRoles.is_default,
                    )
                )
            ).scalar()
            or 2
        )

    def _add(self, profile: int, status: int, role: int):
        nick = self.nickname(profile)
        if not nick:
            raise Rejected("brigade_member_not_found")
        incoming = pg.insert(GamespyBrigadesMembers).values(
            {
                "brigade_id": sa.bindparam("bid"),
                "role_id": sa.bindparam("role"),
                "profile_id": sa.bindparam("profile"),
                "nickname": sa.bindparam("nick"),
                "status": sa.bindparam("status"),
            }
        )
        self.run(
            incoming.on_conflict_do_update(
                index_elements=["brigade_id", "profile_id"],
                set_={
                    "role_id": incoming.excluded.role_id,
                    "nickname": incoming.excluded.nickname,
                    "status": incoming.excluded.status,
                    "title": sa.literal(""),
                    "added_at": sa.func.now(),
                },
            ).execution_options(dml_strategy="orm"),
            profile=profile,
            role=role,
            nick=nick,
            status=status,
        )

    def save(self, node: dict) -> list[dict]:
        node = node.get("Brigade", {})
        if number(node, "GameID") != self.game:
            raise Rejected("object_not_found")
        # SDK fields are required but cannot set identity or transfer leadership.
        number(node, "CreatorProfileID")
        number(node, "LeaderProfileID")
        bid = number(node, "BrigadeID", 0)
        name = string(node, "Name", maxlen=128)
        tag = string(node, "Tag", maxlen=64)
        recruiting = number(node, "RecruitingType", 0)
        if recruiting > 3:
            raise Rejected("action_is_not_valid")
        if bid:
            old = self.group(bid)
            if old.leader_id != self.actor:
                raise Rejected("profile_is_not_brigade_leader")
            if old.name.casefold() != name.casefold():
                raise Rejected("brigade_name_is_immutable")
        else:
            self._available(self.actor)
        args = {
            "name": name,
            "tag": tag,
            "url": string(node, "Url", ""),
            "motd": string(node, "MotD", ""),
            "recruiting": recruiting,
        }
        conflict = self.run(
            sa.select(
                sa.func.lower(GamespyBrigadesGroups.name)
                == sa.func.lower(sa.bindparam("name"))
            )
            .select_from(GamespyBrigadesGroups)
            .where(
                sa.and_(
                    (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                    (GamespyBrigadesGroups.brigade_id != sa.bindparam("bid")),
                    GamespyBrigadesGroups.disbanded_at.is_(None),
                    sa.or_(
                        (
                            sa.func.lower(GamespyBrigadesGroups.name)
                            == sa.func.lower(sa.bindparam("name"))
                        ),
                        (
                            sa.func.lower(GamespyBrigadesGroups.tag)
                            == sa.func.lower(sa.bindparam("tag"))
                        ),
                    ),
                )
            )
            .limit(sa.literal(1)),
            **args,
        ).first()
        if conflict:
            raise Rejected(
                "brigade_name_already_exists"
                if conflict[0]
                else "brigade_tag_already_exists"
            )
        if bid:
            self.run(
                sa.update(GamespyBrigadesGroups)
                .values(
                    {
                        "tag": sa.bindparam("tag"),
                        "url": sa.bindparam("url"),
                        "recruiting": sa.bindparam("recruiting"),
                        "motd": sa.bindparam("motd"),
                    }
                )
                .where(GamespyBrigadesGroups.brigade_id == sa.bindparam("bid"))
                .execution_options(synchronize_session=False),
                **args,
            )
        else:
            self.bid = self.run(
                pg.insert(GamespyBrigadesGroups)
                .values(
                    {
                        "game_id": sa.bindparam("game"),
                        "name": sa.bindparam("name"),
                        "tag": sa.bindparam("tag"),
                        "url": sa.bindparam("url"),
                        "creator_id": sa.bindparam("actor"),
                        "leader_id": sa.bindparam("actor"),
                        "recruiting": sa.bindparam("recruiting"),
                        "motd": sa.bindparam("motd"),
                    }
                )
                .returning(GamespyBrigadesGroups.brigade_id)
                .execution_options(dml_strategy="orm"),
                **args,
            ).scalar_one()
            self.run(
                pg.insert(GamespyBrigadesRoles)
                .values(
                    [
                        {
                            "brigade_id": sa.bindparam("bid"),
                            "role_id": sa.literal(1),
                            "name": sa.literal("Leader"),
                            "is_default": sa.false(),
                            "entitlements": list(range(1, 9)),
                        },
                        {
                            "brigade_id": sa.bindparam("bid"),
                            "role_id": sa.literal(2),
                            "name": sa.literal("Member"),
                            "is_default": sa.true(),
                            "entitlements": [7],
                        },
                    ]
                )
                .execution_options(dml_strategy="orm")
            )
            self._add(self.actor, ACTIVE | LEADER, 1)
        self.record("BrigadeUpdate" if bid else "BrigadeCreate", self.actor, access=15)
        return [{"BrigadeID": self.bid}]

    def search(self, action: str, node: dict) -> list[dict]:
        if action == "BrigadesByProfileIDGet":
            rows = self.run(
                sa.select(
                    GamespyBrigadesGroups.brigade_id,
                    GamespyBrigadesGroups.game_id,
                    GamespyBrigadesGroups.name,
                    GamespyBrigadesGroups.tag,
                    GamespyBrigadesGroups.url,
                    GamespyBrigadesGroups.creator_id,
                    GamespyBrigadesGroups.leader_id,
                    GamespyBrigadesGroups.recruiting,
                    GamespyBrigadesGroups.motd,
                    GamespyBrigadesGroups.created_at,
                    GamespyBrigadesGroups.disbanded_at,
                )
                .select_from(
                    sa.join(
                        GamespyBrigadesGroups,
                        GamespyBrigadesMembers,
                        GamespyBrigadesGroups.brigade_id
                        == GamespyBrigadesMembers.brigade_id,
                    )
                )
                .where(
                    sa.and_(
                        (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                        GamespyBrigadesGroups.disbanded_at.is_(None),
                        (GamespyBrigadesMembers.profile_id == sa.bindparam("target")),
                        (
                            GamespyBrigadesMembers.status.op("&")(sa.literal(3))
                            != sa.literal(0)
                        ),
                    )
                )
                .order_by(GamespyBrigadesGroups.brigade_id)
                .limit(sa.literal(512)),
                target=number(node, "TargetProfileID"),
            ).all()
            if not rows:
                raise Rejected("object_not_found")
            return [_group(r) for r in rows]
        params = node.get("ExtraParams", [])
        if len(params) > 6 or any(not isinstance(p, str) or p.strip() for p in params):
            raise Rejected("unexpected_search_criteria")
        limit = min(512, number(node, "MaxResults", 512))
        pattern = string(node, "SearchPattern", "", 128)
        if action == "PlayerSearch":
            bid = number(node, "OnBrigade", 0)
            if not bid and not pattern:
                raise Rejected("search_criteria_not_met")
            if bid:
                self.group(bid)
            rows = self.run(
                sa.select(
                    GamespyBrigadesMembers.member_id,
                    GamespyBrigadesMembers.brigade_id,
                    GamespyBrigadesMembers.role_id,
                    GamespyBrigadesMembers.profile_id,
                    GamespyBrigadesMembers.nickname,
                    GamespyBrigadesMembers.title,
                    GamespyBrigadesMembers.status,
                    GamespyBrigadesMembers.added_at,
                )
                .select_from(
                    sa.join(
                        sa.join(
                            GamespyBrigadesMembers,
                            GamespyBrigadesGroups,
                            GamespyBrigadesMembers.brigade_id
                            == GamespyBrigadesGroups.brigade_id,
                        ),
                        Profiles,
                        (Profiles.id == GamespyBrigadesMembers.profile_id),
                    )
                )
                .where(
                    sa.and_(
                        (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                        GamespyBrigadesGroups.disbanded_at.is_(None),
                        sa.or_(
                            (sa.bindparam("bid") == sa.literal(0)),
                            (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                        ),
                        (
                            sa.func.strpos(
                                sa.func.lower(Profiles.nick),
                                sa.func.lower(sa.bindparam("pattern")),
                            )
                            > sa.literal(0)
                        ),
                    )
                )
                .order_by(GamespyBrigadesMembers.member_id)
                .limit(sa.bindparam("lim")),
                pattern=pattern,
                lim=limit,
            ).all()
            if not rows:
                raise Rejected("object_not_found")
            return [_member(r) for r in rows]
        if not pattern and all(
            k not in node for k in ("BrigadeID", "BrigadeRecruitingType", "DateCreated")
        ):
            raise Rejected("search_criteria_not_met")
        bid = number(node, "BrigadeID", 0)
        recruiting = (
            number(node, "BrigadeRecruitingType")
            if "BrigadeRecruitingType" in node
            else -1
        )
        created = (
            datetime.fromtimestamp(node["DateCreated"], UTC)
            if "DateCreated" in node
            else None
        )
        rows = self.run(
            sa.select(
                GamespyBrigadesGroups.brigade_id,
                GamespyBrigadesGroups.game_id,
                GamespyBrigadesGroups.name,
                GamespyBrigadesGroups.tag,
                GamespyBrigadesGroups.url,
                GamespyBrigadesGroups.creator_id,
                GamespyBrigadesGroups.leader_id,
                GamespyBrigadesGroups.recruiting,
                GamespyBrigadesGroups.motd,
                GamespyBrigadesGroups.created_at,
                GamespyBrigadesGroups.disbanded_at,
            )
            .select_from(GamespyBrigadesGroups)
            .where(
                sa.and_(
                    (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                    GamespyBrigadesGroups.disbanded_at.is_(None),
                    sa.or_(
                        (sa.bindparam("id") == sa.literal(0)),
                        (GamespyBrigadesGroups.brigade_id == sa.bindparam("id")),
                    ),
                    sa.or_(
                        (sa.bindparam("recruiting") == sa.literal(-1)),
                        (
                            GamespyBrigadesGroups.recruiting
                            == sa.bindparam("recruiting")
                        ),
                    ),
                    sa.or_(
                        sa.cast(
                            sa.bindparam("created"), sa.DateTime(timezone=True)
                        ).is_(None),
                        (GamespyBrigadesGroups.created_at >= sa.bindparam("created")),
                    ),
                    sa.or_(
                        (
                            sa.func.strpos(
                                sa.func.lower(GamespyBrigadesGroups.name),
                                sa.func.lower(sa.bindparam("pattern")),
                            )
                            > sa.literal(0)
                        ),
                        (
                            sa.func.strpos(
                                sa.func.lower(GamespyBrigadesGroups.tag),
                                sa.func.lower(sa.bindparam("pattern")),
                            )
                            > sa.literal(0)
                        ),
                    ),
                )
            )
            .order_by(GamespyBrigadesGroups.brigade_id)
            .limit(sa.bindparam("lim")),
            id=bid,
            recruiting=recruiting,
            created=created,
            pattern=pattern,
            lim=limit,
        ).all()
        if not rows:
            raise Rejected("object_not_found")
        return [_group(r) for r in rows]

    def perform(self, group: Row, node: dict):
        action = string(node, "Action")
        self_actions = {"RequestJoin", "InviteAccept", "InviteDecline", "LeaveBrigade"}
        permissions = {
            "Invite": 1,
            "RescindInvite": 1,
            "RequestAccept": 4,
            "RequestDecline": 4,
            "RemoveMember": 2,
            "BanMember": 3,
        }
        if action in self_actions:
            target = self.actor
        elif action in permissions:
            target = number(node, "TargetProfileID")
            if action != "RemoveMember" or target != self.actor:
                self.require(permissions[action])
        else:
            raise ValueError
        member = self.membership(target)
        if action in ("Invite", "RequestJoin"):
            if member and member.status != INACTIVE:
                raise Rejected("no_permission_for_action")
            if action == "RequestJoin" and group.recruiting >= 2:
                raise Rejected("brigade_is_invite_only")
            if (
                self.run(
                    sa.select(sa.func.count())
                    .select_from(GamespyBrigadesMembers)
                    .where(
                        sa.and_(
                            (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                            (
                                GamespyBrigadesMembers.status.op("&")(sa.literal(13))
                                != sa.literal(0)
                            ),
                        )
                    )
                ).scalar_one()
                >= 64
            ):
                raise Rejected("brigade_is_full")
            self._available(target)
            status = (
                INVITED
                if action == "Invite"
                else REQUESTED
                if group.recruiting == 1
                else ACTIVE
            )
            self._add(target, status, self._default())
        elif not member:
            raise Rejected("brigade_member_not_found")
        elif action in (
            "InviteAccept",
            "InviteDecline",
            "RescindInvite",
            "RequestAccept",
            "RequestDecline",
        ):
            required = REQUESTED if action.startswith("Request") else INVITED
            if member.status != required:
                raise Rejected(
                    "member_has_not_requested_to_join"
                    if required == REQUESTED
                    else "brigade_member_not_found"
                )
            if action.endswith("Accept"):
                self._available(target)
                self.run(
                    sa.update(GamespyBrigadesMembers)
                    .values({"status": sa.literal(1)})
                    .where(GamespyBrigadesMembers.member_id == sa.bindparam("id"))
                    .execution_options(synchronize_session=False),
                    id=member.member_id,
                )
            else:
                self.run(
                    sa.delete(GamespyBrigadesMembers)
                    .where(GamespyBrigadesMembers.member_id == sa.bindparam("id"))
                    .execution_options(synchronize_session=False),
                    id=member.member_id,
                )
        else:
            if member.status & LEADER:
                raise Rejected("leader_cannot_be_removed")
            if member.status in (BLOCKED, KICKED) and action != "BanMember":
                raise Rejected("brigade_member_has_already_been_removed")
            status = (
                BLOCKED
                if action == "BanMember"
                else INACTIVE
                if target == self.actor
                else KICKED
            )
            self.run(
                sa.update(GamespyBrigadesMembers)
                .values(
                    {"status": sa.bindparam("status"), "role_id": sa.bindparam("role")}
                )
                .where(GamespyBrigadesMembers.member_id == sa.bindparam("id"))
                .execution_options(synchronize_session=False),
                status=status,
                role=self._default(),
                id=member.member_id,
            )
        self.record(action, target)

    def update_member(self, action: str, group: Row, node: dict):
        if action == "BrigadeMemberEmailAndNickUpdate":
            if not self.membership(self.actor):
                raise Rejected("brigade_member_not_found")
            self.run(
                sa.update(GamespyBrigadesMembers)
                .values({"nickname": sa.bindparam("nick")})
                .where(
                    sa.and_(
                        (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                        (GamespyBrigadesMembers.profile_id == sa.bindparam("actor")),
                    )
                )
                .execution_options(synchronize_session=False),
                nick=self.nickname(self.actor),
            )
            self.record(action, self.actor)
            return
        member = self.run(
            sa.select(
                GamespyBrigadesMembers.member_id,
                GamespyBrigadesMembers.brigade_id,
                GamespyBrigadesMembers.role_id,
                GamespyBrigadesMembers.profile_id,
                GamespyBrigadesMembers.nickname,
                GamespyBrigadesMembers.title,
                GamespyBrigadesMembers.status,
                GamespyBrigadesMembers.added_at,
            )
            .select_from(GamespyBrigadesMembers)
            .where(
                sa.and_(
                    (GamespyBrigadesMembers.member_id == sa.bindparam("member")),
                    (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                    (
                        GamespyBrigadesMembers.status.op("&")(sa.literal(1))
                        != sa.literal(0)
                    ),
                )
            ),
            member=number(node, "BrigadeMemberID"),
        ).first()
        if not member:
            raise Rejected("brigade_member_not_found")
        if action == "BrigadeMemberPromoteLeader":
            if group.leader_id != self.actor:
                raise Rejected("profile_is_not_brigade_leader")
            self.run(
                sa.update(GamespyBrigadesMembers)
                .values({"role_id": sa.bindparam("role"), "status": sa.literal(1)})
                .where(
                    sa.and_(
                        (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                        (GamespyBrigadesMembers.profile_id == sa.bindparam("actor")),
                    )
                )
                .execution_options(synchronize_session=False),
                role=self._default(),
            )
            self.run(
                sa.update(GamespyBrigadesMembers)
                .values({"role_id": sa.literal(1), "status": sa.literal(17)})
                .where(GamespyBrigadesMembers.member_id == sa.bindparam("member"))
                .execution_options(synchronize_session=False),
                member=member.member_id,
            )
            self.run(
                sa.update(GamespyBrigadesGroups)
                .values({"leader_id": sa.bindparam("leader")})
                .where(GamespyBrigadesGroups.brigade_id == sa.bindparam("bid"))
                .execution_options(synchronize_session=False),
                leader=member.profile_id,
            )
        else:
            self.require(6)
            role = number(node, "RoleID")
            if member.status & LEADER or role == 1:
                raise Rejected("role_is_a_protected_game_role")
            if not self.run(
                sa.select(sa.literal(1))
                .select_from(GamespyBrigadesRoles)
                .where(
                    sa.and_(
                        (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                        (GamespyBrigadesRoles.role_id == sa.bindparam("role")),
                    )
                ),
                role=role,
            ).scalar():
                raise Rejected("object_not_found")
            self.run(
                sa.update(GamespyBrigadesMembers)
                .values(
                    {"role_id": sa.bindparam("role"), "title": sa.bindparam("title")}
                )
                .where(GamespyBrigadesMembers.member_id == sa.bindparam("member"))
                .execution_options(synchronize_session=False),
                role=role,
                title=string(node, "CustomTitle", "", 128),
                member=member.member_id,
            )
        self.record(action, member.profile_id)

    def roles(self, action: str, node: dict) -> list[dict]:
        roles = self.run(
            sa.select(
                GamespyBrigadesRoles.brigade_id,
                GamespyBrigadesRoles.role_id,
                GamespyBrigadesRoles.name,
                GamespyBrigadesRoles.is_default,
                GamespyBrigadesRoles.entitlements,
            )
            .select_from(GamespyBrigadesRoles)
            .where(GamespyBrigadesRoles.brigade_id == sa.bindparam("bid"))
            .order_by(GamespyBrigadesRoles.role_id)
            .limit(sa.literal(512))
        ).all()
        if action == "RoleListByBrigadeIDGet":
            return [
                {
                    "BrigadeID": self.bid,
                    "RoleID": r.role_id,
                    "RoleName": r.name,
                    "IsDefault": r.is_default,
                    "IsGameRole": r.role_id <= 2,
                }
                for r in roles
            ]
        if action.startswith("RoleEntitlementList"):
            pairs = [(r.role_id, e) for r in roles for e in r.entitlements]
            if action == "RoleEntitlementListByRoleIDGet":
                role = number(node, "RoleID")
                return [{"EntitlementID": e} for r, e in pairs if r == role]
            if action == "RoleEntitlementListByEntitlementIDGet":
                entitlement = number(node, "EntitlementID")
                return [{"RoleID": r} for r, e in pairs if e == entitlement]
            return [
                {"RoleEntitlementID": i, "RoleID": r, "EntitlementID": e}
                for i, (r, e) in enumerate(pairs[:512], 1)
            ]
        self.require(6)
        fields = node.get("Role", {}) if action == "RoleUpdate" else node
        role = number(fields, "RoleID", 0 if action == "RoleUpdate" else None)
        existing = next((r for r in roles if r.role_id == role), None)
        if role and role <= 2:
            raise Rejected("role_is_a_protected_game_role")
        if role and not existing:
            raise Rejected("object_not_found")
        if action == "RoleUpdate":
            name = string(fields, "RoleName", maxlen=128)
            value = string(fields, "IsDefault", "0").lower()
            if value not in ("1", "0", "true", "false"):
                raise ValueError
            default = value in ("1", "true")
            rights = sorted({int(str(n)) for n in node.get("EntitlementIDs", [])})
            if any(i < 1 or i > len(ENTITLEMENTS) for i in rights):
                raise Rejected("action_is_not_valid")
            if not role:
                if len(roles) >= 512:
                    raise Rejected("no_permission_for_action")
                role = max(r.role_id for r in roles) + 1
            if default:
                self.run(
                    sa.update(GamespyBrigadesRoles)
                    .values({"is_default": sa.false()})
                    .where(
                        sa.and_(
                            (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                            GamespyBrigadesRoles.is_default,
                        )
                    )
                    .execution_options(synchronize_session=False)
                )
            incoming = pg.insert(GamespyBrigadesRoles).values(
                {
                    "brigade_id": sa.bindparam("bid"),
                    "role_id": sa.bindparam("role"),
                    "name": sa.bindparam("name"),
                    "is_default": sa.bindparam("flag"),
                    "entitlements": sa.bindparam("rights"),
                }
            )
            self.run(
                incoming.on_conflict_do_update(
                    index_elements=["brigade_id", "role_id"],
                    set_={
                        "name": incoming.excluded.name,
                        "is_default": incoming.excluded.is_default,
                        "entitlements": incoming.excluded.entitlements,
                    },
                ).execution_options(dml_strategy="orm"),
                role=role,
                name=name,
                flag=default,
                rights=rights,
            )
            if not default and existing and existing.is_default:
                self.run(
                    sa.update(GamespyBrigadesRoles)
                    .values({"is_default": sa.true()})
                    .where(
                        sa.and_(
                            (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                            (GamespyBrigadesRoles.role_id == sa.literal(2)),
                        )
                    )
                    .execution_options(synchronize_session=False)
                )
            self.record(action)
            return [{"RoleID": role}]
        if not existing:
            raise Rejected("object_not_found")
        if action == "RoleRemove":
            self.run(
                sa.update(GamespyBrigadesMembers)
                .values({"role_id": sa.bindparam("new")})
                .where(
                    sa.and_(
                        (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                        (GamespyBrigadesMembers.role_id == sa.bindparam("role")),
                    )
                )
                .execution_options(synchronize_session=False),
                role=role,
                new=2 if existing.is_default else self._default(),
            )
            self.run(
                sa.delete(GamespyBrigadesRoles)
                .where(
                    sa.and_(
                        (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                        (GamespyBrigadesRoles.role_id == sa.bindparam("role")),
                    )
                )
                .execution_options(synchronize_session=False),
                role=role,
            )
            if existing.is_default:
                self.run(
                    sa.update(GamespyBrigadesRoles)
                    .values({"is_default": sa.true()})
                    .where(
                        sa.and_(
                            (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                            (GamespyBrigadesRoles.role_id == sa.literal(2)),
                        )
                    )
                    .execution_options(synchronize_session=False)
                )
        else:
            entitlement = number(node, "EntitlementID")
            if not 1 <= entitlement <= len(ENTITLEMENTS):
                raise Rejected("action_is_not_valid")
            current = set(existing.entitlements)
            if action == "RoleEntitlementRemove":
                if entitlement not in current:
                    raise Rejected("object_not_found")
                current.remove(entitlement)
            else:
                current.add(entitlement)
            self.run(
                sa.update(GamespyBrigadesRoles)
                .values({"entitlements": sa.bindparam("rights")})
                .where(
                    sa.and_(
                        (GamespyBrigadesRoles.brigade_id == sa.bindparam("bid")),
                        (GamespyBrigadesRoles.role_id == sa.bindparam("role")),
                    )
                )
                .execution_options(synchronize_session=False),
                role=role,
                rights=sorted(current),
            )
        self.record(action)
        return []

    def message(self, action: str, node: dict):
        message = string(node, "Message")
        to = 0
        if action == "BrigadeMemberMessageSend":
            to = number(node, "ToProfileID")
            b_alias = aliased(GamespyBrigadesMembers, name="b")
            bid = self.run(
                sa.select(GamespyBrigadesGroups.brigade_id)
                .select_from(
                    sa.join(
                        sa.join(
                            GamespyBrigadesGroups,
                            GamespyBrigadesMembers,
                            (
                                GamespyBrigadesGroups.brigade_id
                                == GamespyBrigadesMembers.brigade_id
                            ),
                        ),
                        b_alias,
                        (GamespyBrigadesGroups.brigade_id == b_alias.brigade_id),
                    )
                )
                .where(
                    sa.and_(
                        (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                        GamespyBrigadesGroups.disbanded_at.is_(None),
                        (GamespyBrigadesMembers.profile_id == sa.bindparam("actor")),
                        (b_alias.profile_id == sa.bindparam("target")),
                        (
                            GamespyBrigadesMembers.status.op("&")(sa.literal(1))
                            != sa.literal(0)
                        ),
                        (b_alias.status.op("&")(sa.literal(1)) != sa.literal(0)),
                    )
                ),
                target=to,
            ).scalar()
            if not bid:
                raise Rejected("requestor_is_not_in_the_same_brigade")
            self.bid = bid
        self.require(7)
        self.run(
            pg.insert(GamespyBrigadesMessages)
            .from_select(
                ["brigade_id", "sender_id", "recipient_id", "body"],
                sa.select(
                    GamespyBrigadesMembers.brigade_id,
                    sa.bindparam("actor"),
                    GamespyBrigadesMembers.profile_id,
                    sa.bindparam("body"),
                )
                .select_from(GamespyBrigadesMembers)
                .where(
                    sa.and_(
                        (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                        (
                            GamespyBrigadesMembers.status.op("&")(sa.literal(1))
                            != sa.literal(0)
                        ),
                        sa.or_(
                            (sa.bindparam("target") == sa.literal(0)),
                            (
                                GamespyBrigadesMembers.profile_id
                                == sa.bindparam("target")
                            ),
                        ),
                    )
                ),
                include_defaults=False,
            )
            .execution_options(dml_strategy="orm"),
            body=message,
            target=to,
        )

    def execute(self, action: str, node: dict) -> list[dict]:
        # Serialize writes affecting the per-game one-membership limit. Every
        # group operation below checks its immutable game id before any writes.
        if not action.endswith(("Get", "Search")):
            self.run(
                sa.select(
                    sa.func.pg_advisory_xact_lock(
                        sa.literal(20808), sa.cast(sa.bindparam("game"), sa.Integer)
                    )
                )
            )
        if action == "BrigadeUpdate":
            return self.save(node)
        if action in ("PlayerSearch", "BrigadeSearch", "BrigadesByProfileIDGet"):
            return self.search(action, node)
        if action == "EntitlementListByGameIDGet":
            return [
                {"EntitlementID": i, "EntitlementName": name}
                for i, name in enumerate(ENTITLEMENTS, 1)
            ]
        if action == "BrigadeMemberBrigadeListByStatusGet":
            rows = self.run(
                sa.select(
                    GamespyBrigadesGroups.name,
                    GamespyBrigadesMembers.brigade_id,
                    GamespyBrigadesMembers.status,
                    GamespyBrigadesMembers.added_at,
                )
                .select_from(
                    sa.join(
                        GamespyBrigadesMembers,
                        GamespyBrigadesGroups,
                        GamespyBrigadesMembers.brigade_id
                        == GamespyBrigadesGroups.brigade_id,
                    )
                )
                .where(
                    sa.and_(
                        (GamespyBrigadesMembers.profile_id == sa.bindparam("actor")),
                        (GamespyBrigadesGroups.game_id == sa.bindparam("game")),
                        GamespyBrigadesGroups.disbanded_at.is_(None),
                        (
                            GamespyBrigadesMembers.status.op("&")(sa.literal(12)).op(
                                "&"
                            )(sa.bindparam("statuses"))
                            != sa.literal(0)
                        ),
                    )
                )
                .order_by(GamespyBrigadesMembers.brigade_id)
                .limit(sa.literal(512)),
                statuses=number(node, "Statuses", 12),
            )
            return [
                {
                    "BrigadeID": r.brigade_id,
                    "DateAdded": r.added_at,
                    "Status": r.status,
                    "BrigadeName": r.name,
                }
                for r in rows
            ]
        if action == "BrigadeMatchHistoryGet":
            return self.history(node, True)
        if action == "BrigadeMemberMessageSend":
            self.message(action, node)
            return []
        group = self.group(
            number(
                node.get("Role", {}) if action == "RoleUpdate" else node, "BrigadeID"
            )
        )
        if action == "BrigadeByIDGet":
            return [_group(group)]
        if action == "BrigadeHistoryGet":
            return self.history(node, False)
        if action.startswith("Role"):
            return self.roles(action, node)
        if action in ("BrigadeMembersByBrigadeIDGet", "BrigadeMemberListByStatusGet"):
            rows = self.run(
                sa.select(
                    GamespyBrigadesMembers.member_id,
                    GamespyBrigadesMembers.brigade_id,
                    GamespyBrigadesMembers.role_id,
                    GamespyBrigadesMembers.profile_id,
                    GamespyBrigadesMembers.nickname,
                    GamespyBrigadesMembers.title,
                    GamespyBrigadesMembers.status,
                    GamespyBrigadesMembers.added_at,
                )
                .select_from(GamespyBrigadesMembers)
                .where(
                    sa.and_(
                        (GamespyBrigadesMembers.brigade_id == sa.bindparam("bid")),
                        (
                            GamespyBrigadesMembers.status.op("&")(sa.bindparam("mask"))
                            != sa.literal(0)
                        ),
                    )
                )
                .order_by(GamespyBrigadesMembers.member_id)
                .limit(sa.literal(512)),
                mask=number(node, "Statuses", 127),
            ).all()
            if not rows:
                raise Rejected("object_not_found")
            return [_member(row) for row in rows]
        if action == "BrigadeDisband":
            if group.leader_id != self.actor:
                raise Rejected("profile_is_not_brigade_leader")
            self.run(
                sa.update(GamespyBrigadesGroups)
                .values({"disbanded_at": sa.func.now()})
                .where(GamespyBrigadesGroups.brigade_id == sa.bindparam("bid"))
                .execution_options(synchronize_session=False)
            )
            self.record(action)
        elif action == "BrigadeMemberPerformAction":
            self.perform(group, node)
        elif action == "BrigadeMessageSend":
            self.message(action, node)
        elif action in (
            "BrigadeMemberUpdate",
            "BrigadeMemberPromoteLeader",
            "BrigadeMemberEmailAndNickUpdate",
        ):
            self.update_member(action, group, node)
        else:
            raise ValueError
        return []


def select_brigades_groups(db: Session, params):
    return db.scalar(
        sa.select(GamespyBrigadesGroups.game_id)
        .select_from(GamespyBrigadesGroups)
        .where(
            sa.and_(
                (GamespyBrigadesGroups.brigade_id == sa.bindparam("bid")),
                GamespyBrigadesGroups.disbanded_at.is_(None),
            )
        )
        .with_for_update(),
        params,
    )
