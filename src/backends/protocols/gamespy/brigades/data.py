"""Transactional brigade state. All authority comes from the authenticated actor."""

from datetime import datetime
from xml.etree.ElementTree import Element

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from .soap import Rejected, child, number, string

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

    def run(self, sql: str, **kw):
        return self.db.execute(
            text(sql), {"game": self.game, "actor": self.actor, "bid": self.bid, **kw}
        )

    def group(self, bid: int) -> Row:
        self.bid = bid
        row = self.run("""SELECT * FROM gamespy.brigades_groups WHERE brigade_id=:bid AND game_id=:game
                        AND disbanded_at IS NULL""").first()
        if not row:
            raise Rejected(6)
        return row

    def nickname(self, profile: int) -> str:
        return (
            self.run(
                """SELECT p.nick FROM gamespy.profiles p JOIN gamespy.users u ON u.id=p.user_id
                         WHERE p.id=:id AND NOT u.deleted AND NOT u.banned""",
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
            """INSERT INTO gamespy.brigades_history
            (brigade_id,actor_id,target_id,access_level,action,notes,actor_name,target_name,match_id)
            VALUES (:bid,:actor,:target,:access,:action,:notes,:source,:name,:match)""",
            target=target,
            access=access,
            action=action,
            notes=notes,
            source=actor_name or self.nickname(self.actor),
            name=target_name or (self.nickname(target) if target else ""),
            match=match,
        )

    def history(self, node: Element, match: bool) -> list[dict]:
        target = number(node, "TargetProfileID", 0)
        level = number(node, "BrigadeHistoryEntryType", 31)
        reference = number(node, "MatchID") if match else 0
        if match and not reference:
            raise Rejected(30)
        rows = self.run(
            """
            SELECT h.* FROM gamespy.brigades_history h
            JOIN gamespy.brigades_groups b ON h.brigade_id=b.brigade_id
            LEFT JOIN gamespy.brigades_members m ON m.brigade_id=b.brigade_id AND m.profile_id=:actor
            WHERE b.game_id=:game AND b.disbanded_at IS NULL
              AND ((:ref>0 AND h.match_id=:ref) OR (:ref=0 AND b.brigade_id=:bid))
              AND (:target=0 OR h.target_id=:target)
              AND (h.access_level & :level)<>0
              AND (h.access_level & CASE WHEN b.leader_id=:actor THEN 14
                                      WHEN (m.status & 1)<>0 THEN 12 ELSE 8 END)<>0
            ORDER BY h.entry_id LIMIT 512""",
            ref=reference,
            target=target,
            level=level,
        ).all()
        if not rows:
            raise Rejected(30 if match else 6)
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
            """SELECT m.*,r.entitlements FROM gamespy.brigades_members m
                        JOIN gamespy.brigades_roles r USING(brigade_id,role_id)
                        WHERE m.brigade_id=:bid AND m.profile_id=:id""",
            id=profile,
        ).first()

    def require(self, permission: int):
        member = self.membership(self.actor)
        if not member or not member.status & ACTIVE:
            raise Rejected(16)
        if permission not in member.entitlements:
            raise Rejected(22)
        return member

    def _available(self, profile: int):
        existing = self.run(
            """SELECT 1 FROM gamespy.brigades_members m JOIN gamespy.brigades_groups g
            USING(brigade_id) WHERE profile_id=:profile AND game_id=:game AND disbanded_at IS NULL
            AND brigade_id<>:bid AND (status & 13)<>0 LIMIT 1""",
            profile=profile,
        ).scalar()
        if existing:
            raise Rejected(13)

    def _default(self) -> int:
        return (
            self.run(
                "SELECT role_id FROM gamespy.brigades_roles WHERE brigade_id=:bid AND is_default"
            ).scalar()
            or 2
        )

    def _add(self, profile: int, status: int, role: int):
        nick = self.nickname(profile)
        if not nick:
            raise Rejected(11)
        self.run(
            """INSERT INTO gamespy.brigades_members(brigade_id,role_id,profile_id,nickname,status)
            VALUES(:bid,:role,:profile,:nick,:status)
            ON CONFLICT(brigade_id,profile_id) DO UPDATE SET role_id=excluded.role_id,
                nickname=excluded.nickname,status=excluded.status,title='',added_at=now()""",
            profile=profile,
            role=role,
            nick=nick,
            status=status,
        )

    def save(self, node: Element) -> list[dict]:
        node = child(node, "Brigade")
        if number(node, "GameID") != self.game:
            raise Rejected(6)
        # SDK fields are required but cannot set identity or transfer leadership.
        number(node, "CreatorProfileID")
        number(node, "LeaderProfileID")
        bid = number(node, "BrigadeID", 0)
        name = string(node, "Name", maxlen=128)
        tag = string(node, "Tag", maxlen=64)
        recruiting = number(node, "RecruitingType", 0)
        if recruiting > 3:
            raise Rejected(29)
        if bid:
            old = self.group(bid)
            if old.leader_id != self.actor:
                raise Rejected(20)
            if old.name.casefold() != name.casefold():
                raise Rejected(7)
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
            """SELECT lower(name)=lower(:name) FROM gamespy.brigades_groups
            WHERE game_id=:game AND brigade_id<>:bid AND disbanded_at IS NULL
              AND (lower(name)=lower(:name) OR lower(tag)=lower(:tag)) LIMIT 1""",
            **args,
        ).first()
        if conflict:
            raise Rejected(4 if conflict[0] else 5)
        if bid:
            self.run(
                """UPDATE gamespy.brigades_groups SET tag=:tag,url=:url,recruiting=:recruiting,
                motd=:motd WHERE brigade_id=:bid""",
                **args,
            )
        else:
            self.bid = self.run(
                """INSERT INTO gamespy.brigades_groups
                (game_id,name,tag,url,creator_id,leader_id,recruiting,motd)
                VALUES(:game,:name,:tag,:url,:actor,:actor,:recruiting,:motd) RETURNING brigade_id""",
                **args,
            ).scalar_one()
            self.run("""INSERT INTO gamespy.brigades_roles (brigade_id,role_id,name,is_default,entitlements)
                VALUES (:bid,1,'Leader',false,'{1,2,3,4,5,6,7,8}'),(:bid,2,'Member',true,'{7}')""")
            self._add(self.actor, ACTIVE | LEADER, 1)
        self.record("BrigadeUpdate" if bid else "BrigadeCreate", self.actor, access=15)
        return [{"BrigadeID": self.bid}]

    def search(self, action: str, node: Element) -> list[dict]:
        if action == "BrigadesByProfileIDGet":
            rows = self.run(
                """SELECT g.* FROM gamespy.brigades_groups g
                JOIN gamespy.brigades_members m USING(brigade_id) WHERE game_id=:game AND
                disbanded_at IS NULL AND profile_id=:target AND (status & 3)<>0 ORDER BY brigade_id LIMIT 512""",
                target=number(node, "TargetProfileID"),
            ).all()
            if not rows:
                raise Rejected(6)
            return [_group(r) for r in rows]
        params = node.findall("ExtraParams")
        if len(params) > 6 or any((p.text or "").strip() for p in params):
            raise Rejected(32)
        limit = min(512, number(node, "MaxResults", 512))
        pattern = string(node, "SearchPattern", "", 128)
        if action == "PlayerSearch":
            bid = number(node, "OnBrigade", 0)
            if not bid and not pattern:
                raise Rejected(31)
            if bid:
                self.group(bid)
            rows = self.run(
                """SELECT m.* FROM gamespy.brigades_members m
                JOIN gamespy.brigades_groups g USING(brigade_id)
                JOIN gamespy.profiles p ON p.id=m.profile_id
                WHERE game_id=:game AND disbanded_at IS NULL AND (:bid=0 OR brigade_id=:bid)
                AND strpos(lower(p.nick),lower(:pattern))>0
                ORDER BY member_id LIMIT :lim""",
                pattern=pattern,
                lim=limit,
            ).all()
            if not rows:
                raise Rejected(6)
            return [_member(r) for r in rows]
        if not pattern and all(
            node.find(k) is None
            for k in ("BrigadeID", "BrigadeRecruitingType", "DateCreated")
        ):
            raise Rejected(31)
        bid = number(node, "BrigadeID", 0)
        recruiting = (
            number(node, "BrigadeRecruitingType")
            if node.find("BrigadeRecruitingType") is not None
            else -1
        )
        date = string(node, "DateCreated", "")
        created = datetime.fromisoformat(date) if date else None
        if created and created.tzinfo is None:
            raise ValueError
        rows = self.run(
            """SELECT * FROM gamespy.brigades_groups WHERE game_id=:game AND disbanded_at IS NULL
            AND (:id=0 OR brigade_id=:id) AND (:recruiting=-1 OR recruiting=:recruiting)
            AND (CAST(:created AS timestamptz) IS NULL OR created_at>=:created)
            AND (strpos(lower(name),lower(:pattern))>0 OR strpos(lower(tag),lower(:pattern))>0)
            ORDER BY brigade_id LIMIT :lim""",
            id=bid,
            recruiting=recruiting,
            created=created,
            pattern=pattern,
            lim=limit,
        ).all()
        if not rows:
            raise Rejected(6)
        return [_group(r) for r in rows]

    def perform(self, group: Row, node: Element):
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
                raise Rejected(22)
            if action == "RequestJoin" and group.recruiting >= 2:
                raise Rejected(9)
            if (
                self.run("""SELECT count(*) FROM gamespy.brigades_members
                           WHERE brigade_id=:bid AND (status & 13)<>0""").scalar_one()
                >= 64
            ):
                raise Rejected(12)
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
            raise Rejected(11)
        elif action in (
            "InviteAccept",
            "InviteDecline",
            "RescindInvite",
            "RequestAccept",
            "RequestDecline",
        ):
            required = REQUESTED if action.startswith("Request") else INVITED
            if member.status != required:
                raise Rejected(10 if required == REQUESTED else 11)
            if action.endswith("Accept"):
                self._available(target)
                self.run(
                    "UPDATE gamespy.brigades_members SET status=1 WHERE member_id=:id",
                    id=member.member_id,
                )
            else:
                self.run(
                    "DELETE FROM gamespy.brigades_members WHERE member_id=:id",
                    id=member.member_id,
                )
        else:
            if member.status & LEADER:
                raise Rejected(17)
            if member.status in (BLOCKED, KICKED) and action != "BanMember":
                raise Rejected(15)
            status = (
                BLOCKED
                if action == "BanMember"
                else INACTIVE
                if target == self.actor
                else KICKED
            )
            self.run(
                """UPDATE gamespy.brigades_members SET status=:status,role_id=:role
                        WHERE member_id=:id""",
                status=status,
                role=self._default(),
                id=member.member_id,
            )
        self.record(action, target)

    def update_member(self, action: str, group: Row, node: Element):
        if action == "BrigadeMemberEmailAndNickUpdate":
            if not self.membership(self.actor):
                raise Rejected(11)
            self.run(
                """UPDATE gamespy.brigades_members SET nickname=:nick
                        WHERE brigade_id=:bid AND profile_id=:actor""",
                nick=self.nickname(self.actor),
            )
            self.record(action, self.actor)
            return
        member = self.run(
            """SELECT * FROM gamespy.brigades_members WHERE member_id=:member
                           AND brigade_id=:bid AND (status & 1)<>0""",
            member=number(node, "BrigadeMemberID"),
        ).first()
        if not member:
            raise Rejected(11)
        if action == "BrigadeMemberPromoteLeader":
            if group.leader_id != self.actor:
                raise Rejected(20)
            self.run(
                "UPDATE gamespy.brigades_members SET role_id=:role,status=1 WHERE brigade_id=:bid AND profile_id=:actor",
                role=self._default(),
            )
            self.run(
                "UPDATE gamespy.brigades_members SET role_id=1,status=17 WHERE member_id=:member",
                member=member.member_id,
            )
            self.run(
                "UPDATE gamespy.brigades_groups SET leader_id=:leader WHERE brigade_id=:bid",
                leader=member.profile_id,
            )
        else:
            self.require(6)
            role = number(node, "RoleID")
            if member.status & LEADER or role == 1:
                raise Rejected(21)
            if not self.run(
                "SELECT 1 FROM gamespy.brigades_roles WHERE brigade_id=:bid AND role_id=:role",
                role=role,
            ).scalar():
                raise Rejected(6)
            self.run(
                """UPDATE gamespy.brigades_members SET role_id=:role,title=:title
                        WHERE member_id=:member""",
                role=role,
                title=string(node, "CustomTitle", "", 128),
                member=member.member_id,
            )
        self.record(action, member.profile_id)

    def roles(self, action: str, node: Element) -> list[dict]:
        roles = self.run(
            "SELECT * FROM gamespy.brigades_roles WHERE brigade_id=:bid ORDER BY role_id LIMIT 512"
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
        fields = child(node, "Role") if action == "RoleUpdate" else node
        role = number(fields, "RoleID", 0 if action == "RoleUpdate" else None)
        existing = next((r for r in roles if r.role_id == role), None)
        if role and role <= 2:
            raise Rejected(21)
        if role and not existing:
            raise Rejected(6)
        if action == "RoleUpdate":
            name = string(fields, "RoleName", maxlen=128)
            value = string(fields, "IsDefault", "0").lower()
            if value not in ("1", "0", "true", "false"):
                raise ValueError
            default = value in ("1", "true")
            rights = sorted({int(n.text or "") for n in node.findall("EntitlementIDs")})
            if any(i < 1 or i > len(ENTITLEMENTS) for i in rights):
                raise Rejected(29)
            if not role:
                if len(roles) >= 512:
                    raise Rejected(22)
                role = max(r.role_id for r in roles) + 1
            if default:
                self.run(
                    "UPDATE gamespy.brigades_roles SET is_default=false WHERE brigade_id=:bid AND is_default"
                )
            self.run(
                """INSERT INTO gamespy.brigades_roles (brigade_id,role_id,name,is_default,entitlements)
                VALUES(:bid,:role,:name,:flag,:rights)
                ON CONFLICT (brigade_id,role_id) DO UPDATE SET name=excluded.name,
                is_default=excluded.is_default,entitlements=excluded.entitlements""",
                role=role,
                name=name,
                flag=default,
                rights=rights,
            )
            if not default and existing and existing.is_default:
                self.run(
                    "UPDATE gamespy.brigades_roles SET is_default=true WHERE brigade_id=:bid AND role_id=2"
                )
            self.record(action)
            return [{"RoleID": role}]
        if not existing:
            raise Rejected(6)
        if action == "RoleRemove":
            self.run(
                """UPDATE gamespy.brigades_members SET role_id=:new WHERE brigade_id=:bid
                        AND role_id=:role""",
                role=role,
                new=2 if existing.is_default else self._default(),
            )
            self.run(
                "DELETE FROM gamespy.brigades_roles WHERE brigade_id=:bid AND role_id=:role",
                role=role,
            )
            if existing.is_default:
                self.run(
                    "UPDATE gamespy.brigades_roles SET is_default=true WHERE brigade_id=:bid AND role_id=2"
                )
        else:
            entitlement = number(node, "EntitlementID")
            if not 1 <= entitlement <= len(ENTITLEMENTS):
                raise Rejected(29)
            current = set(existing.entitlements)
            if action == "RoleEntitlementRemove":
                if entitlement not in current:
                    raise Rejected(6)
                current.remove(entitlement)
            else:
                current.add(entitlement)
            self.run(
                "UPDATE gamespy.brigades_roles SET entitlements=:rights WHERE brigade_id=:bid AND role_id=:role",
                role=role,
                rights=sorted(current),
            )
        self.record(action)
        return []

    def message(self, action: str, node: Element):
        message = string(node, "Message")
        to = 0
        if action == "BrigadeMemberMessageSend":
            to = number(node, "ToProfileID")
            bid = self.run(
                """SELECT g.brigade_id FROM gamespy.brigades_groups g
                JOIN gamespy.brigades_members a ON g.brigade_id=a.brigade_id
                JOIN gamespy.brigades_members b ON g.brigade_id=b.brigade_id
                WHERE g.game_id=:game AND g.disbanded_at IS NULL AND a.profile_id=:actor
                  AND b.profile_id=:target AND (a.status & 1)<>0 AND (b.status & 1)<>0""",
                target=to,
            ).scalar()
            if not bid:
                raise Rejected(14)
            self.bid = bid
        self.require(7)
        self.run(
            """INSERT INTO gamespy.brigades_messages(brigade_id,sender_id,recipient_id,body)
                    SELECT brigade_id,:actor,profile_id,:body FROM gamespy.brigades_members
                    WHERE brigade_id=:bid AND (status & 1)<>0 AND (:target=0 OR profile_id=:target)""",
            body=message,
            target=to,
        )

    def execute(self, action: str, node: Element) -> list[dict]:
        # Serialize writes affecting the per-game one-membership limit. Every
        # group operation below checks its immutable game id before any writes.
        if not action.endswith(("Get", "Search")):
            self.run("SELECT pg_advisory_xact_lock(20808,CAST(:game AS integer))")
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
                """SELECT name,brigade_id,status,added_at FROM gamespy.brigades_members
               JOIN gamespy.brigades_groups USING(brigade_id)
               WHERE profile_id=:actor AND game_id=:game AND disbanded_at IS NULL
               AND (status & 12 & :statuses)<>0 ORDER BY brigade_id LIMIT 512""",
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
            number(child(node, "Role") if action == "RoleUpdate" else node, "BrigadeID")
        )
        if action == "BrigadeByIDGet":
            return [_group(group)]
        if action == "BrigadeHistoryGet":
            return self.history(node, False)
        if action.startswith("Role"):
            return self.roles(action, node)
        if action in ("BrigadeMembersByBrigadeIDGet", "BrigadeMemberListByStatusGet"):
            rows = self.run(
                """SELECT * FROM gamespy.brigades_members
                    WHERE brigade_id=:bid AND (status & :mask)<>0 ORDER BY member_id LIMIT 512""",
                mask=number(node, "Statuses", 127),
            ).all()
            if not rows:
                raise Rejected(6)
            return [_member(row) for row in rows]
        if action == "BrigadeDisband":
            if group.leader_id != self.actor:
                raise Rejected(20)
            self.run(
                "UPDATE gamespy.brigades_groups SET disbanded_at=now() WHERE brigade_id=:bid"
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
        text("""SELECT game_id FROM gamespy.brigades_groups WHERE brigade_id=:bid
                    AND disbanded_at IS NULL FOR UPDATE"""),
        params,
    )
