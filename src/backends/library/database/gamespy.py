import enum
from datetime import datetime
from uuid import UUID as UUIDValue

from sqlalchemy import (
    UUID,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from backends.library.database.base import Base
from core.contracts.natneg.enums import (
    NatClientIndex,
    NatPortMappingScheme,
    NatPortType,
    NatType,
)
from core.contracts.presence_connection_manager.enums import (
    GPStatusCode,
)
from core.contracts.query_report.enums import GameServerStatus


class IntEnum(TypeDecorator[enum.Enum]):
    impl = SmallInteger
    cache_ok = True

    def __init__(self, enumtype, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._enumtype = enumtype

    def process_bind_param(self, value: enum.Enum | None, dialect):
        return None if value is None else value.value

    def process_result_value(self, value, dialect):
        return None if value is None else self._enumtype(value)


class GameSpyBase(Base):
    __abstract__ = True
    __table_args__ = ({"schema": "gamespy"},)


class Users(GameSpyBase):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String, nullable=False)
    email_verified: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    last_ip: Mapped[str | None] = mapped_column(INET)
    last_online: Mapped[datetime | None] = mapped_column(
        DateTime, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )
    created_date: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False,
    )
    banned: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )


class Profiles(GameSpyBase):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("gamespy.users.id"), nullable=False)
    nick: Mapped[str] = mapped_column(nullable=False, unique=True)
    server_flag: Mapped[int] = mapped_column(
        nullable=False, default=0, server_default=text("0")
    )
    status: Mapped[GPStatusCode] = mapped_column(
        IntEnum(GPStatusCode), default=GPStatusCode.OFFLINE, server_default=text("0")
    )
    status_string: Mapped[str] = mapped_column(
        default="I love UniSpy", server_default=text("'I love UniSpy'")
    )
    extra_info: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )


class SubProfiles(GameSpyBase):
    __tablename__ = "subprofiles"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    unique_nick: Mapped[str | None] = mapped_column()
    namespace_id: Mapped[int] = mapped_column(
        nullable=False, default=0, server_default=text("0")
    )
    partner_id: Mapped[int] = mapped_column(
        nullable=False, default=0, server_default=text("0")
    )
    product_id: Mapped[int | None] = mapped_column()
    game_name: Mapped[str | None] = mapped_column(Text)
    cd_key_enc: Mapped[str | None] = mapped_column()
    firewall: Mapped[int] = mapped_column(
        SmallInteger, default=0, server_default=text("0")
    )
    port: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    auth_token: Mapped[str | None] = mapped_column()
    session_key: Mapped[str | None] = mapped_column()


class Blacklist(GameSpyBase):
    __tablename__ = "black_list"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    target_id: Mapped[int] = mapped_column(nullable=False)
    namespace_id: Mapped[int] = mapped_column(Integer, nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class FriendRequest(GameSpyBase):
    __tablename__ = "friend_request"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sender_profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    receiver_profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    namespace_id: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class Friendlist(GameSpyBase):
    __tablename__ = "friend_list"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    target_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    namespace_id: Mapped[int] = mapped_column(Integer, nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class Games(GameSpyBase):
    __tablename__ = "games"

    game_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    game_name: Mapped[str] = mapped_column(nullable=False)
    secret_key: Mapped[str | None] = mapped_column()
    description: Mapped[str] = mapped_column(String(4095), nullable=False)
    disabled: Mapped[bool] = mapped_column(default=False, server_default=text("false"))


class GroupList(GameSpyBase):
    __tablename__ = "grouplist"

    group_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    game_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.games.game_id"), nullable=False
    )
    room_name: Mapped[str] = mapped_column(Text, nullable=False)


class Messages(GameSpyBase):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    namespace_id: Mapped[int] = mapped_column(nullable=False)

    type: Mapped[int | None] = mapped_column()

    from_user_id: Mapped[int] = mapped_column(nullable=False)
    to_user_id: Mapped[int] = mapped_column(nullable=False)
    date: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)


class Partner(GameSpyBase):
    __tablename__ = "partner"

    partner_id: Mapped[int] = mapped_column(primary_key=True)
    partner_name: Mapped[str] = mapped_column(nullable=False)


class PStorage(GameSpyBase):
    __tablename__ = "pstorage"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("gamespy.profiles.id"), nullable=False
    )
    persist_type: Mapped[int] = mapped_column(nullable=False)
    data_index: Mapped[int] = mapped_column(nullable=False)
    data: Mapped[str] = mapped_column(nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class GameStatusSnapShot(GameSpyBase):
    __tablename__ = "game_status_snapshot"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    connection_id: Mapped[int] = mapped_column()
    session_key: Mapped[str] = mapped_column(Text)
    game_name: Mapped[str] = mapped_column(Text)

    game_data: Mapped[dict] = mapped_column(JSONB)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class SakeStorage(GameSpyBase):
    __tablename__ = "sakestorage"
    game_id: Mapped[int | None]
    owner_id: Mapped[int | None]
    lock_digest: Mapped[str | None] = mapped_column(Text)
    lock_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    table_id: Mapped[str] = mapped_column(nullable=False)
    record: Mapped[dict] = mapped_column(JSONB, nullable=False)


class InitPacketCaches(GameSpyBase):
    __tablename__ = "init_packet_caches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cookie: Mapped[int] = mapped_column(BigInteger, nullable=False)
    server_id: Mapped[str] = mapped_column(UUID, nullable=False)
    version: Mapped[int] = mapped_column(nullable=False)
    port_type: Mapped[NatPortType] = mapped_column(IntEnum(NatPortType), nullable=False)
    client_index: Mapped[NatClientIndex] = mapped_column(
        IntEnum(NatClientIndex), nullable=False
    )
    game_name: Mapped[str | None] = mapped_column(nullable=True)
    use_game_port: Mapped[bool] = mapped_column(nullable=False)
    public_ip: Mapped[str] = mapped_column(nullable=False)
    public_port: Mapped[int] = mapped_column(nullable=False)
    private_ip: Mapped[str] = mapped_column(nullable=False)
    private_port: Mapped[int] = mapped_column(nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class NatResultCaches(GameSpyBase):
    __tablename__ = "nat_result_caches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cookie: Mapped[int] = mapped_column(BigInteger, nullable=False)
    public_ip: Mapped[str] = mapped_column(INET, nullable=False)
    private_ip: Mapped[str] = mapped_column(INET, nullable=False)
    is_success: Mapped[bool] = mapped_column(nullable=False)
    port_mapping_scheme: Mapped[NatPortMappingScheme] = mapped_column(
        IntEnum(NatPortMappingScheme), nullable=False
    )
    nat_type: Mapped[NatType] = mapped_column(IntEnum(NatType), nullable=False)
    port_type: Mapped[NatPortType] = mapped_column(IntEnum(NatPortType), nullable=False)
    client_index: Mapped[NatClientIndex] = mapped_column(
        IntEnum(NatClientIndex), nullable=False
    )
    game_name: Mapped[str] = mapped_column()
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class RelayServerCaches(GameSpyBase):
    __tablename__ = "relay_server_caches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    server_id: Mapped[str] = mapped_column(UUID, nullable=False)
    public_ip: Mapped[str] = mapped_column(nullable=False)
    public_port: Mapped[int] = mapped_column(nullable=False)
    client_count: Mapped[int] = mapped_column(nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class ChatChannelCaches(GameSpyBase):
    __tablename__ = "chat_channel_caches"

    channel_name: Mapped[str] = mapped_column(primary_key=True, nullable=False)
    server_id: Mapped[str] = mapped_column(UUID, nullable=False)
    creator: Mapped[str | None] = mapped_column()
    game_name: Mapped[str] = mapped_column(nullable=False)
    room_name: Mapped[str] = mapped_column(nullable=False)
    topic: Mapped[str | None] = mapped_column()
    password: Mapped[str | None] = mapped_column()
    group_id: Mapped[int] = mapped_column(nullable=False)
    max_num_user: Mapped[int] = mapped_column(nullable=False)
    key_values: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    invited_nicks: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    modes: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    banned_nicks: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class ChatUserCaches(GameSpyBase):
    """
    each user only have a unique nick caches, but have multiple user caches
    """

    __tablename__ = "chat_user_caches"

    nick_name: Mapped[str | None] = mapped_column(primary_key=True, nullable=False)
    server_id: Mapped[str] = mapped_column(UUID, nullable=False)
    user_name: Mapped[str | None] = mapped_column()
    game_name: Mapped[str | None] = mapped_column()
    remote_ip: Mapped[str] = mapped_column(INET, nullable=False)
    remote_port: Mapped[int] = mapped_column(nullable=False)
    key_value: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class ChatChannelUserCaches(GameSpyBase):
    __tablename__ = "chat_channel_user_caches"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nick_name: Mapped[str] = mapped_column(
        ForeignKey("gamespy.chat_user_caches.nick_name", ondelete="CASCADE"),
        nullable=False,
    )
    user_name: Mapped[str] = mapped_column(String, nullable=False)
    channel_name: Mapped[str] = mapped_column(
        ForeignKey("gamespy.chat_channel_caches.channel_name", ondelete="CASCADE"),
        nullable=False,
    )
    server_id: Mapped[UUID] = mapped_column(UUID, nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )
    is_voiceable: Mapped[bool] = mapped_column(nullable=False)
    is_channel_operator: Mapped[bool] = mapped_column(nullable=False)
    is_channel_creator: Mapped[bool] = mapped_column(nullable=False)
    """
    use to identify a user
    """
    remote_ip: Mapped[str] = mapped_column(INET, nullable=False)
    remote_port: Mapped[int] = mapped_column(nullable=False)
    key_values: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )


class GameServerCaches(GameSpyBase):
    __tablename__ = "game_server_caches"

    id: Mapped[int] = mapped_column(primary_key=True)
    instant_key: Mapped[str | None] = mapped_column(String(10))
    server_id: Mapped[str] = mapped_column(UUID, nullable=False)
    host_ip_address: Mapped[str] = mapped_column(INET, nullable=False)
    game_name: Mapped[str] = mapped_column(nullable=False)
    query_report_port: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[GameServerStatus] = mapped_column(IntEnum(GameServerStatus))
    data: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    available: Mapped[bool | None] = mapped_column()
    update_time: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.now, server_default=text("CURRENT_TIMESTAMP")
    )


class WebSession(GameSpyBase):
    __tablename__ = "web_sessions"
    digest: Mapped[str] = mapped_column(Text, primary_key=True)
    game_id: Mapped[int]
    profile_id: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now() + interval '1 day'")
    )
    __table_args__ = (Index("web_session_expiry", "expires_at"), {"schema": "gamespy"})


class AtlasSession(GameSpyBase):
    __tablename__ = "atlas_sessions"
    id: Mapped[UUIDValue] = mapped_column(UUID, primary_key=True)
    game_id: Mapped[int]
    host_id: Mapped[int]
    host_connection: Mapped[UUIDValue] = mapped_column(UUID)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class AtlasConnection(GameSpyBase):
    __tablename__ = "atlas_connections"
    id: Mapped[UUIDValue] = mapped_column(UUID, primary_key=True)
    session_id: Mapped[UUIDValue] = mapped_column(
        ForeignKey("gamespy.atlas_sessions.id")
    )
    profile_id: Mapped[int]
    snapshot: Mapped[bytes | None] = mapped_column(LargeBinary)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("session_id", "profile_id"),
        {"schema": "gamespy"},
    )


Index("sake_owner", SakeStorage.game_id, SakeStorage.table_id, SakeStorage.owner_id)
Index(
    "snapshot_stream_game",
    GameStatusSnapShot.game_data["stream"].astext,
    GameStatusSnapShot.game_name,
    GameStatusSnapShot.session_key,
    GameStatusSnapShot.connection_id,
    unique=True,
)
