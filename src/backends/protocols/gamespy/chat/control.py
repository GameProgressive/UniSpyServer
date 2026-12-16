import hmac

import sqlalchemy as sa
from sqlalchemy.exc import SQLAlchemyError

from backends.library.abstractions.contracts import DataResponse
from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatUserCaches,
    Profiles,
    SubProfiles,
    Users,
)
from core.contracts.chat.messages import KillNotification
from core.contracts.chat.requests import ControlRequest as ControlCommand
from core.contracts.chat.results import ControlReply, ControlResult
from core.settings import runtime_options

from . import data, routing
from .brocker import get_brocker
from .handlers import HandlerBase
from .policy import policies
from .requests import RequestBase


class ControlRequest(RequestBase):
    data: ControlCommand


class ControlResponse(DataResponse):
    result: ControlResult


def authorized(db, profile_id):
    allowed = runtime_options.get("UNISPY_CHAT_OPERATOR_IDS", "").split(",")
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
        irc = req.irc
        cmd = irc.command
        if not req.command_name or req.command_name.value != cmd:
            raise ValueError("Invalid chat command")
        args = [*irc.params]
        if irc.trailing:
            args.append(irc.trailing)
        user = self._user
        nick = user.nick_name if user and user.nick_name else "*"
        result = self._result = ControlResult()

        def reply(code, body):
            result.replies.append(ControlReply(code=code, recipient=nick, message=body))

        def notice(message):
            result.replies.append(ControlReply(recipient=nick, message=message))

        if cmd == "LUSERS":
            count = (
                db.query(ChatUserCaches)
                .filter(ChatUserCaches.user_name.is_not(None))
                .count()
            )
            reply(251, f":There are {count} users")
            return
        if cmd == "USERHOST":
            target = data.get_user_cache_by_nick_name(args[0], db) if args else user
            if target:
                host = "unispy.net" if target is not user else str(target.remote_ip)
                result.replies.append(
                    ControlReply(
                        code=302,
                        recipient=nick if args else None,
                        message=f":{target.nick_name}=+{target.user_name or 'user'}@{host}",
                    )
                )
            return
        required = {
            "OPER": 3,
            "REGISTERNICK": 2,
            "SETGROUP": 2,
            "KILL": 2,
        }
        if len(args) < required.get(cmd, 1):
            reply(461, f"{cmd} :Not enough parameters")
            return
        if cmd == "REGISTERNICK":
            if not req.profile_id:
                reply(451, ":You have not registered")
                return
            if not self.register_nick(req.profile_id, args):
                reply(711, "0 \\ :Registration failed")
            else:
                result.registered_nick = args[1]
            return
        if not user or not user.user_name or nick == self._request.info.ip_addr:
            reply(451, ":You have not registered")
            return
        if cmd == "SETGROUP":
            channel = (
                db.query(ChatChannelCaches)
                .filter_by(channel_name=args[0])
                .with_for_update()
                .first()
            )
            member = data.get_channel_user_cache_by_nick_name(args[0], nick, db)
            if not channel:
                reply(403, f"{args[0]} :No such channel")
            elif not member or not member.is_channel_operator:
                reply(482, f"{args[0]} :You're not channel operator")
            else:
                channel.key_values = {**channel.key_values, "groupname": args[1]}
            return
        if cmd == "OPER":
            row = (
                db.query(Profiles, Users)
                .join(Users, Profiles.user_id == Users.id)
                .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
                .filter(
                    SubProfiles.namespace_id == 0, SubProfiles.unique_nick == args[0]
                )
                .one_or_none()
            )
            if (
                row
                and authorized(db, row[0].id)
                and row[1].email.casefold() == args[1].casefold()
                and hmac.compare_digest(row[1].password.encode(), args[2].encode())
            ):
                result.operator_id = row[0].id
                reply(381, ":You are now an IRC operator")
            else:
                notice("Authentication failed")
            return
        if not authorized(db, req.operator_id):
            reply(481, ":Permission Denied- You're not an IRC operator")
            return
        if cmd == "KILL":
            endpoint = routing.private_endpoint(db, args[0])
            if not endpoint:
                reply(401, f"{args[0]} :No such nick/channel")
                return
            server, address = endpoint
            event = KillNotification(
                sender_server_id=self._request.info.server_id,
                recipient_server=server,
                recipient_endpoint=address,
                nick=args[0],
                message=f"KILLED by {nick}: {args[1]}",
            )
            result.kill_event = event.model_dump_json()
        elif cmd in {
            "SETCHANPROPS",
            "LISTCHANPROPS",
            "DELCHANPROPS",
            "SETUSERMODE",
            "LISTUSERMODES",
            "DELUSERMODE",
        }:
            for message in policies.execute(cmd, args, nick, req.properties):
                if isinstance(message, str):
                    notice(message)
                else:
                    label, properties = message
                    result.replies.append(
                        ControlReply(
                            recipient=nick, message=label, properties=properties
                        )
                    )

    def register_nick(self, profile_id: int, args: list[str]) -> bool:
        db = self._session
        namespace, name = args[:2]
        if (
            not namespace.isascii()
            or not namespace.isdigit()
            or int(namespace) > 2147483647
            or not name
            or name == "*"
            or any(c.isspace() or c in "\\:" for c in name)
        ):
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
