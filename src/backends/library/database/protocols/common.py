from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class CommonArcadeChatclubs(ProtocolBase):
    __tablename__ = "arcade_chatclubs"
    __table_args__: ClassVar = {"schema": "common"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    profile_id = mapped_column(sa.Integer, nullable=False)
    title = mapped_column(sa.Text, nullable=False)
    private_password = mapped_column(sa.LargeBinary, nullable=True)
    channel = mapped_column(sa.Text, nullable=True)


class CommonBrokerEvents(ProtocolBase):
    __tablename__ = "broker_events"
    __table_args__: ClassVar = {"schema": "common"}
    id = mapped_column(sa.Uuid, primary_key=True)
    topic = mapped_column(sa.Text, nullable=False)
    payload = mapped_column(sa.Text, nullable=False)
    recorded_at = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.clock_timestamp()
    )
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class CommonMlsChannelPlayers(ProtocolBase):
    __tablename__ = "mls_channel_players"
    __table_args__: ClassVar = {"schema": "common"}
    channel_id = mapped_column(sa.Integer, nullable=False)
    accountid = mapped_column(sa.Integer, primary_key=True)
    joined_at = mapped_column(sa.BigInteger, nullable=False)


class CommonMlsChannels(ProtocolBase):
    __tablename__ = "mls_channels"
    __table_args__: ClassVar = {"schema": "common"}
    channelid = mapped_column(sa.Integer, primary_key=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    max_players = mapped_column(sa.Integer, nullable=False)


class CommonPartnerRequestNonces(ProtocolBase):
    __tablename__ = "partner_request_nonces"
    __table_args__: ClassVar = {"schema": "common"}
    nonce_hash = mapped_column(sa.Text, primary_key=True)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class CommonChatChannels(ProtocolBase):
    """Read-only projection of channels across protocols."""

    __tablename__ = "chat_channels"
    __table_args__: ClassVar = {"schema": "common"}
    protocol = mapped_column(sa.Text, primary_key=True)
    application = mapped_column(sa.Text, primary_key=True)
    channel_id = mapped_column(sa.Text, primary_key=True)
    title = mapped_column(sa.Text)
    capacity = mapped_column(sa.Integer)
