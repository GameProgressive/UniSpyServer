import sqlalchemy as sa
from sqlalchemy.exc import SQLAlchemyError

from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatUserCaches,
    Profiles,
    SubProfiles,
    Users,
)
from backends.services.account_grants import owns
from core.configs import CONFIG
from core.contracts.chat.messages import KillNotification
from core.contracts.chat.results import ControlReply, ControlResult

from . import data, routing
from .brocker import get_brocker
from .handlers import HandlerBase
from .policy import policies
from .requests import ControlRequest as ControlRequest
from .responses import ControlResponse as ControlResponse


def authorized(db, profile_id):
    allowed = (CONFIG.gamespy.chat.operator_ids or "").split(",")
    if not profile_id or str(profile_id) not in {s.strip() for s in allowed}:
        return False
    return (
        db.query(Users)
        .join(Profiles)
        .filter(
            Profiles.id == profile_id, Users.deleted.is_(False), Users.banned.is_(False)
        )
        .first()
        is not None
    )


class ControlHandler(HandlerBase):
    _request: ControlRequest
    _result: ControlResult
    response: ControlResponse

    def _request_check(self):
        self._get_user()

    def _data_operate(self):
        db = self._session
        req = self._request.data
        cmd = req.action
        user = self._user
        nick = user.nick_name if user and user.nick_name else "*"
        result = self._result = ControlResult()

        def reply(outcome, **values):
            result.replies.append(
                ControlReply(outcome=outcome, recipient=nick, **values)
            )

        if cmd == "count_users":
            count = (
                db.query(ChatUserCaches)
                .filter(ChatUserCaches.user_name.is_not(None))
                .count()
            )
            reply("population", count=count)
            return
        if cmd == "lookup_user":
            target = (
                data.get_user_cache_by_nick_name(req.target, db) if req.target else user
            )
            if target:
                result.replies.append(
                    ControlReply(
                        outcome="user",
                        recipient=nick if req.target else None,
                        subject=target.nick_name or "",
                        username=target.user_name or "",
                        host=str(target.remote_ip) if target is user else "",
                    )
                )
            return
        if cmd == "register_nick":
            if not req.profile_id:
                reply("unregistered")
                return
            if not self.register_nick(req.profile_id, req.namespace, req.target):
                reply("registration_failed")
            else:
                result.registered_nick = req.target
            return
        if not user or not user.user_name or nick == self._request.info.ip_addr:
            reply("unregistered")
            return
        if cmd == "rename_group":
            channel = (
                db.query(ChatChannelCaches)
                .filter_by(channel_name=req.target)
                .with_for_update()
                .first()
            )
            member = data.get_channel_user_cache_by_nick_name(req.target, nick, db)
            if not channel:
                reply("missing_channel", subject=req.target)
            elif not member or not member.is_channel_operator:
                reply("channel_forbidden", subject=req.target)
            else:
                channel.key_values = {**channel.key_values, "groupname": req.group_name}
            return
        if cmd == "authorize_operator":
            row = (
                db.query(Profiles, Users)
                .join(Users, Profiles.user_id == Users.id)
                .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
                .filter(
                    SubProfiles.namespace_id == 0, SubProfiles.unique_nick == req.target
                )
                .one_or_none()
            )
            if (
                row
                and authorized(db, row[0].id)
                and row[1].email.casefold() == req.email.casefold()
                and owns(req.grant, row[1].account_grant)
            ):
                result.operator_id = row[0].id
                reply("operator")
            else:
                reply("authentication_failed")
            return
        if not authorized(db, req.operator_id):
            reply("forbidden")
            return
        if cmd == "disconnect_user":
            endpoint = routing.private_endpoint(db, req.target)
            if not endpoint:
                reply("missing_user", subject=req.target)
                return
            server, address = endpoint
            event = KillNotification(
                sender_server_id=self._request.info.server_id,
                recipient_server=server,
                recipient_endpoint=address,
                nick=req.target,
                message=req.reason,
            )
            result.kill_event = event.model_dump_json()
        elif cmd in {
            "set_channel_policy",
            "list_channel_policies",
            "delete_channel_policy",
            "set_user_policy",
            "list_user_policies",
            "delete_user_policy",
        }:
            for message in policies.execute(
                cmd, req.target, req.policy_id, nick, req.properties
            ):
                if isinstance(message, str):
                    reply(message)
                else:
                    label, properties = message
                    if "password" in properties.fields:
                        properties = properties.model_copy(deep=True)
                        properties.fields.pop("password")
                        properties.grant_envelope = None
                    result.replies.append(
                        ControlReply(
                            recipient=nick, outcome=label, properties=properties
                        )
                    )

    def register_nick(self, profile_id: int, namespace: int | None, name: str) -> bool:
        db = self._session
        if namespace is None or not name:
            return False
        db.execute(
            sa.select(
                sa.func.pg_advisory_xact_lock(
                    sa.bindparam("ns"), sa.func.hashtext(sa.bindparam("nick"))
                )
            ),
            {"ns": int(namespace), "nick": name},
        )
        scope = db.query(SubProfiles).filter_by(namespace_id=int(namespace))
        owned = scope.filter_by(profile_id=profile_id).with_for_update().all()
        if (
            not owned
            or scope.filter(
                SubProfiles.unique_nick == name, SubProfiles.profile_id != profile_id
            ).first()
        ):
            return False
        for sub in owned:
            sub.unique_nick = name
        return True

    def handle(self):
        super().handle()
        raw = self.response.result.kill_event
        if (
            raw
            and KillNotification.model_validate_json(raw).recipient_server
            != self._request.info.server_id
        ):
            try:
                get_brocker().publish_message(raw)
            except SQLAlchemyError:
                self.logger.exception("Remote KILL delivery failed")
