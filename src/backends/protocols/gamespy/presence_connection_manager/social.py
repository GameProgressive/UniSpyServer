from sqlalchemy import and_, or_

import core.contracts.presence_connection_manager.requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import (
    Blacklist,
    Friendlist,
    FriendRequest,
    Profiles,
    SubProfiles,
    Users,
)
from backends.protocols.gamespy.partner import is_managed
from backends.services.chat.service import ChatService
from core.contracts.presence_connection_manager.enums import CommandName, GPStatusCode
from core.contracts.presence_connection_manager.social import (
    SocialResult,
)

from .requests import SocialRequest as SocialRequest
from .responses import SocialResponse as SocialResponse


class SocialHandler(HandlerBase):
    _request: SocialRequest
    _result: SocialResult
    response: SocialResponse
    command: CommandName

    def _data_operate(self) -> None:
        db = self._session
        req = self._request.data
        f = req.request_dict
        cmd = req.command_name
        if cmd != self.command:
            raise ValueError("Mismatched GP command")
        result = SocialResult(operation_id=req.operation_id)
        self._result = result
        sub = db.get(SubProfiles, req.actor)
        from .tickets import resolve, revoke

        if (
            not sub
            or sub.profile_id != req.profile
            or resolve(req.ticket, db) != req.profile
        ):
            result.error = 4
            return
        p = db.query(Profiles).filter_by(id=req.profile).with_for_update().one()
        if cmd == CommandName.QUIET:
            try:
                flags = int(f.get("quiet") or 0)
            except ValueError:
                flags = 0
            result.quiet_flags = flags & 0xFFFFFFFF if -1 <= flags <= 0xFFFFFFFF else 0
            return
        if cmd == CommandName.REVOKE:
            target = f.get("profileid", "")
            if (
                not target.isascii()
                or not target.isdigit()
                or len(target) > 10
                or int(target) > 2147483647
            ):
                result.error = 0xF00
                return
            removed = (
                db.query(Friendlist)
                .filter_by(
                    profile_id=int(target),
                    target_id=p.id,
                    namespace_id=sub.namespace_id,
                )
                .delete()
            )
            if not removed:
                result.error = 0xF01
                return
            result.kind = 6
            result.recipients = [int(target)]
            result.message = "I have revoked you from my list.|signed|d41d8cd98f00b204e9800998ecf8427e"
            return
        if cmd == CommandName.DELPROFILE:
            if f.get("namespaceid", str(sub.namespace_id)) != str(sub.namespace_id):
                result.error = 0xC00
                return
            # Serialize sibling deletions before checking the last profile.
            db.query(Users).filter_by(id=p.user_id).with_for_update().one()
            scope = (
                db.query(SubProfiles)
                .join(Profiles)
                .filter(
                    Profiles.user_id == p.user_id,
                    SubProfiles.namespace_id == sub.namespace_id,
                )
            )
            if not scope.filter(Profiles.id != p.id).first():
                result.error = 0xC01
                return
            for relation in (Friendlist, Blacklist):
                db.query(relation).filter(
                    relation.namespace_id == sub.namespace_id,
                    or_(relation.profile_id == p.id, relation.target_id == p.id),
                ).delete()
            db.query(FriendRequest).filter(
                FriendRequest.namespace_id == sub.namespace_id,
                or_(
                    FriendRequest.sender_profile_id == p.id,
                    FriendRequest.receiver_profile_id == p.id,
                ),
            ).delete()
            db.query(SubProfiles).filter_by(
                profile_id=p.id, namespace_id=sub.namespace_id
            ).delete()
            revoke(req.ticket, db)
            return
        extra = dict(p.extra_info or {})
        if cmd in (CommandName.UPDATEPRO, CommandName.UPDATEUI):
            user = db.query(Users).filter_by(id=p.user_id).with_for_update().one()
            allowed = fnt.ExtraInfo.model_fields.keys() - {
                "adminrights",
                "subscription",
            }
            changes = fnt.ExtraInfo.model_validate(
                {k: v for k, v in f.items() if k in allowed and v != ""}
            )
            if cmd == CommandName.UPDATEUI:
                email = f.get("email", user.email).strip()
                from backends.services import game_auth

                if (
                    is_managed(db, user.id)
                    or not game_auth.allows_password(user.account_grant)
                ) and (email != user.email or req.password_hash):
                    result.error = 0x501
                    return
                if (
                    not email
                    or "@" not in email
                    or db.query(Users)
                    .filter(Users.email == email, Users.id != user.id)
                    .first()
                ):
                    result.error = 0x501
                    return
                if user.email != email:
                    user.email = email
                    user.email_verified = False
                if req.password_hash and req.password_hash.startswith(game_auth.PREFIX):
                    result.error = 0x501
                    return
                if req.password_hash:
                    if not req.grant_envelope:
                        result.error = 0x501
                        return
                    user.grant_envelope = req.grant_envelope
                    user.account_grant = req.password_hash
                for key in (
                    "cpuspeed",
                    "connectionid",
                    "connectionspeed",
                    "hasnetwork",
                ):
                    if key in f:
                        extra[key] = int(f[key])
            else:
                nick = f.get("nick", p.nick).strip()
                unique = f.get("uniquenick")
                if (
                    not nick
                    or db.query(Profiles)
                    .filter(
                        Profiles.nick == nick,
                        Profiles.id != p.id,
                    )
                    .first()
                ):
                    result.error = 0x401
                    return
                if unique:
                    if (
                        db.query(SubProfiles)
                        .filter(
                            SubProfiles.namespace_id == sub.namespace_id,
                            SubProfiles.unique_nick == unique,
                            SubProfiles.id != sub.id,
                        )
                        .first()
                    ):
                        result.error = 0x401
                        return
                    sub.unique_nick = unique
                p.nick = nick
            p.extra_info = {**extra, **changes.model_dump(exclude_unset=True)}
            return
        if cmd == CommandName.INVITETO:
            products = f.get("products", f.get("productid", ""))
            p.extra_info = {
                **extra,
                "invitable_products": [
                    int(i)
                    for i in products.split(",")
                    if i.strip().isascii() and i.strip().isdigit()
                ],
            }
            return
        roster = db.query(Friendlist).filter_by(
            profile_id=p.id, namespace_id=sub.namespace_id
        )
        if cmd == CommandName.DELBUDDY:
            target = int(
                f.get("delprofileid") or f.get("profileid") or f.get("buddyid") or 0
            )
            if not target and (
                nick := f.get("uniquenick") or f.get("nick") or f.get("user")
            ):
                target = (
                    db.query(SubProfiles.profile_id)
                    .join(Profiles)
                    .filter(
                        SubProfiles.namespace_id == sub.namespace_id,
                        or_(SubProfiles.unique_nick == nick, Profiles.nick == nick),
                    )
                    .scalar()
                )
            if not target or not roster.filter_by(target_id=target).first():
                result.error = 0xB01
                return
            db.query(Friendlist).filter(
                Friendlist.namespace_id == sub.namespace_id,
                or_(
                    and_(Friendlist.profile_id == p.id, Friendlist.target_id == target),
                    and_(Friendlist.profile_id == target, Friendlist.target_id == p.id),
                ),
            ).delete(synchronize_session=False)
            return
        blocked = db.query(Blacklist).filter(
            Blacklist.namespace_id == sub.namespace_id,
            or_(Blacklist.profile_id == p.id, Blacklist.target_id == p.id),
        )
        routes = ChatService.contact_routes(
            p.id,
            (friend.target_id for friend in roster),
            ((edge.profile_id, edge.target_id) for edge in blocked),
        )
        if cmd == CommandName.STATUSINFO:
            state = GPStatusCode(int(f.get("state", 1)))
            p.status = state
            p.status_string = f.get(
                "richstatus", f.get("rechstatus", p.status_string or "")
            )
            fields = {
                k: f.get(k, "0")
                for k in (
                    "state",
                    "bip",
                    "bport",
                    "hostip",
                    "hprivip",
                    "qport",
                    "hport",
                    "sessflags",
                    "qmodeflags",
                )
            }
            fields.update(
                state=str(state.value),
                rstatus=p.status_string,
                gameType=f.get("gametype", ""),
                gameVnt=f.get("gamevariant", ""),
                gameMn=f.get("gamemapname", ""),
                product=f.get("productid", f.get("gameid", "0")),
            )
            p.extra_info = {**extra, "statusinfo": fields}
            result.status = fields
            result.recipients = sorted(ChatService.broadcast(routes))
            return
        target = int(f.get("t") or f.get("profileid") or 0)
        recipients = ChatService.whisper(target, routes)
        if not recipients:
            result.error = 0x901
            return
        if cmd == CommandName.PINVITE:
            product = int(f.get("productid", 0))
            location = (
                f.get("location")
                or extra.get("locstring")
                or extra.get("location")
                or ""
            )
            result.kind = 101
            result.message = f"|p|{product}|l|{location}"
        elif cmd == CommandName.BM:
            result.kind = int(f.get("bm") or 1)
            if result.kind not in (1, 5, 102, 103):
                result.error = 0x900
                return
            result.message = f.get("msg", "")
        else:
            raise ValueError("Invalid social command")
        result.recipients = recipients


class UpdateProfileHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.UPDATEPRO
    response: SocialResponse


class UpdateUserInfoHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.UPDATEUI
    response: SocialResponse


class DelBuddyHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.DELBUDDY
    response: SocialResponse


class BuddyMessageHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.BM
    response: SocialResponse


class StatusInfoHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.STATUSINFO
    response: SocialResponse


class InviteToHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.INVITETO
    response: SocialResponse


class PlayerInviteHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.PINVITE
    response: SocialResponse


class QuietHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.QUIET
    response: SocialResponse


class RevokeHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.REVOKE
    response: SocialResponse


class DeleteProfileHandler(SocialHandler):
    _request: SocialRequest
    _result: SocialResult
    command = CommandName.DELPROFILE
    response: SocialResponse
