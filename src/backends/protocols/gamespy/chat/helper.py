from dataclasses import dataclass
from typing import cast
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatChannelUserCaches,
    ChatUserCaches,
)
from backends.services.chat.modes import ChannelPolicy, MemberPolicy
from backends.services.chat.service import Admission, ChatService
from core.contracts.chat.enums import ChannelMemberMode, ChannelMemberRole, ChannelMode
from core.contracts.chat.exceptions import (
    BadChannelKeyException,
    ChannelOperatorRequiredException,
    InviteOnlyChanException,
    NoSuchChannelException,
    TooManyChannelsException,
)

from . import data
from .policy import matches, policies
from .requests import JoinRequest, ModeRequest


def channel_policy(
    channel: ChatChannelCaches, *, overrides: bool = True
) -> ChannelPolicy:
    overlay = policies.channel(channel.channel_name) if overrides else None
    props = overlay.fields if overlay else {}
    modes = list(channel.channel_modes)
    if overlay:
        modes.extend(mode.value for mode in overlay.modes if mode not in modes)
    return ChannelPolicy(
        modes,
        props.get("password", channel.password),
        int(props.get("limit", channel.max_num_user)) or None,
        list(channel.ban_rules),
        overlay.grant_envelope
        if overlay and "password" in props
        else channel.grant_envelope,
    )


class ChannelHelper:
    @staticmethod
    def add_member(
        channel: ChatChannelCaches, user: ChatUserCaches, session: Session
    ) -> ChatChannelUserCaches:
        data.check_channel_user_trash_data(channel, user, session)

        is_creator = channel.creator == user.nick_name
        chan_user = ChatChannelUserCaches(
            server_id=user.server_id,
            nick_name=user.nick_name,
            user_name=user.user_name,
            channel_name=channel.channel_name,
            role=ChannelMemberRole.OWNER if is_creator else ChannelMemberRole.MEMBER,
            member_modes=[ChannelMemberMode.VOICE],
            remote_ip=user.remote_ip,
            remote_port=user.remote_port,
        )
        session.add(chan_user)

        session.flush()
        return chan_user

    @staticmethod
    def quit(
        channel: ChatChannelCaches, quiter: ChatChannelUserCaches, session: Session
    ) -> None:
        assert isinstance(quiter, ChatChannelUserCaches)
        assert isinstance(channel, ChatChannelCaches)
        assert isinstance(quiter.channel_name, str)
        assert isinstance(channel.channel_name, str)

        if quiter.channel_name != channel.channel_name:
            print("user is not in channel, so can not quit")
            return
        session.delete(quiter)
        session.flush()

    @staticmethod
    def kick(
        session: Session,
        channel: ChatChannelCaches,
        kicker: ChatChannelUserCaches,
        kickee: ChatChannelUserCaches,
    ) -> None:
        assert isinstance(channel, ChatChannelCaches)
        assert isinstance(kicker, ChatChannelUserCaches)
        assert isinstance(kickee, ChatChannelUserCaches)
        assert isinstance(kicker.channel_name, str)
        assert isinstance(channel.channel_name, str)
        assert isinstance(kickee.channel_name, str)
        if not kicker.is_channel_operator or not ChatService.same_channel(
            channel=channel.channel_name,
            actor_channel=kicker.channel_name,
            target_channel=kickee.channel_name,
        ):
            raise BadChannelKeyException(
                "kick failed, kicker is not channel operator", channel.channel_name
            )
        session.delete(kickee)
        session.flush()

    @staticmethod
    def invite(
        channel: ChatChannelCaches,
        inviter: ChatChannelUserCaches,
        invitee: ChatUserCaches,
    ) -> None:
        assert isinstance(channel.channel_name, str)
        if str(inviter.channel_name) != str(channel.channel_name):
            raise InviteOnlyChanException(
                f"The inviter:{inviter.nick_name} is not a user in channel:{channel.channel_name}",
                channel.channel_name,
            )

        assert isinstance(invitee.nick_name, str)
        channel.invitations = [*channel.invitations, invitee.nick_name]

    @staticmethod
    def create(
        server_id: UUID,
        channel_name: str,
        password: str | None,
        game_name: str,
        room_name: str,
        topic: str,
        group_id: int,
        max_num_user: int,
        key_values: dict,
        session: Session,
        channel_modes: list,
        creator: str | None = None,
        grant_envelope: str | None = None,
    ) -> ChatChannelCaches:
        # check whether if channel exist, if not user is creator
        is_exist = data.is_channel_exist(channel_name, game_name, session)
        if is_exist:
            raise NoSuchChannelException(
                f"Channel: {channel_name} is already exist, can not create a new one",
                channel_name,
            )
        cache = ChatChannelCaches(
            server_id=server_id,
            channel_name=channel_name,
            password=password,
            grant_envelope=grant_envelope,
            game_name=game_name,
            room_name=room_name,
            topic=topic,
            group_id=group_id,
            max_num_user=max_num_user,
            key_values=key_values,
            creator=creator,
            channel_modes=channel_modes,
        )
        session.add(cache)
        session.flush()

        return cache

    @staticmethod
    def change_modes(
        channel: ChatChannelCaches,
        changer: ChatChannelUserCaches,
        request: ModeRequest,
        session: Session,
    ):
        members: dict[str, tuple[ChatChannelUserCaches, MemberPolicy]] = {}

        def lookup(name: str) -> MemberPolicy:
            if name not in members:
                row = data.get_channel_user_cache_by_nick_name(
                    channel.channel_name, name, session
                )
                if not row:
                    from core.contracts.chat.exceptions import UserNotInChannelException

                    raise UserNotInChannelException(
                        "They aren't on that channel", channel.channel_name
                    )
                members[name] = (
                    row,
                    MemberPolicy(ChannelMemberRole(row.role), list(row.member_modes)),
                )
            return members[name][1]

        state = channel_policy(channel, overrides=False)
        actor = MemberPolicy(
            ChannelMemberRole(changer.role), list(changer.member_modes)
        )
        try:
            ChatService.change_modes(actor, state, request.data.changes, lookup)
        except PermissionError as error:
            raise ChannelOperatorRequiredException(
                str(error), channel.channel_name
            ) from error
        channel.channel_modes = state.modes
        channel.max_num_user = state.capacity or 0
        channel.password = state.password
        channel.grant_envelope = state.grant_envelope
        channel.ban_rules = state.bans
        for row, member in members.values():
            row.role = member.role
            row.member_modes = member.modes
        session.flush()

    @staticmethod
    def get_channel_all_nicks(
        channel: ChatChannelCaches, session: Session
    ) -> list[ChatChannelUserCaches]:
        assert channel is not None
        assert isinstance(channel.channel_name, str)
        users = data.get_channel_user_caches_by_name(channel.channel_name, session)
        return users

    @staticmethod
    def update_channel_key_values(
        kv: dict, channel: ChatChannelCaches, session: Session
    ):
        channel.key_values = kv
        session.flush()


@dataclass
class PeerChatMembership:
    db: Session
    user: ChatUserCaches
    request: JoinRequest
    flags: set[str] | None = None

    def find(self) -> ChatChannelCaches | None:
        # Serialize joins for the same user and room, including first creation.
        name = self.request.data.channel_name
        self.db.query(ChatUserCaches).filter_by(
            nick_name=self.user.nick_name
        ).with_for_update().one()
        self.db.execute(
            sa.select(
                sa.func.pg_advisory_xact_lock(
                    sa.literal(17321), sa.func.hashtext(sa.bindparam("name"))
                )
            ),
            {"name": name},
        )
        rooms = self.db.query(ChatChannelUserCaches).filter_by(
            nick_name=self.user.nick_name
        )
        if rooms.count() >= 64 and not rooms.filter_by(channel_name=name).first():
            raise TooManyChannelsException(f"{name} :You have joined too many channels")
        return (
            self.db.query(ChatChannelCaches)
            .filter_by(channel_name=name)
            .with_for_update()
            .one_or_none()
        )

    def create(self) -> ChatChannelCaches:
        return ChannelHelper.create(
            server_id=self.request.info.server_id,
            channel_name=self.request.data.channel_name,
            password=self.request.data.password,
            grant_envelope=self.request.data.grant_envelope,
            game_name=cast(str, self.user.game_name),
            room_name="",
            topic="",
            key_values={},
            channel_modes=[
                ChannelMode.NO_EXTERNAL_MESSAGES,
                ChannelMode.OPERATOR_ONLY_TOPIC,
            ],
            creator=self.user.nick_name,
            group_id=0,
            max_num_user=100,
            session=self.db,
        )

    def rules(self, channel: ChatChannelCaches) -> Admission:
        nick = self.user.nick_name
        self.flags = policies.resolve(
            channel.channel_name, self.user, self.request.data.profile_id
        )
        state = channel_policy(channel)
        from backends.services.account_grants import owns

        assigned = state.password
        supplied = self.request.data.password or ""
        if assigned and not owns(supplied, assigned):
            raise BadChannelKeyException(
                "Invalid channel password", channel.channel_name
            )
        host = f"{nick}!{self.user.user_name}@{self.user.remote_ip}"
        return ChatService.admission(
            state,
            occupied=self.db.query(ChatChannelUserCaches)
            .filter_by(channel_name=channel.channel_name)
            .count(),
            invited=ChannelMemberMode.INVITED in self.flags
            or nick in channel.invitations,
            banned=ChannelMemberMode.BANNED in self.flags
            or any(
                matches(mask, host if "!" in mask or "@" in mask else str(nick))
                for mask in channel.ban_rules
            ),
        )

    def add(self, channel: ChatChannelCaches) -> ChatChannelUserCaches:
        channel.invitations = [
            n for n in channel.invitations if n != self.user.nick_name
        ]
        member = ChannelHelper.add_member(channel, self.user, self.db)
        if self.flags and not member.is_channel_creator:
            if ChannelMemberRole.OWNER in self.flags:
                member.role = ChannelMemberRole.OWNER
            elif ChannelMemberRole.OPERATOR in self.flags:
                member.role = ChannelMemberRole.OPERATOR
        return member
