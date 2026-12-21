from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class SceDmeClients(ProtocolBase):
    __tablename__ = "dme_clients"
    __table_args__: ClassVar = {"schema": "sce"}
    service = mapped_column(sa.Text, nullable=False)
    token_hash = mapped_column(sa.LargeBinary, nullable=False)
    connection_id = mapped_column(sa.Text, primary_key=True)
    accountid = mapped_column(sa.Integer, nullable=False)
    world_id = mapped_column(sa.Integer, nullable=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    player_id = mapped_column(sa.SmallInteger, nullable=False)
    peer_ip = mapped_column(sa.Text, nullable=False)
    udp_ip = mapped_column(sa.Text, nullable=True)
    udp_port = mapped_column(sa.Integer, nullable=True)
    ready = mapped_column(sa.Boolean, nullable=False)
    server_session = mapped_column(sa.Boolean, nullable=False)
    server_authenticated = mapped_column(sa.Boolean, nullable=False)
    recv_flag = mapped_column(sa.SmallInteger, nullable=False)


class SceDnasErrorResponse(ProtocolBase):
    __tablename__ = "dnas_error_response"
    __table_args__: ClassVar = {"schema": "sce"}
    singleton = mapped_column(sa.Boolean, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)


class SceDnasResponses(ProtocolBase):
    __tablename__ = "dnas_responses"
    __table_args__: ClassVar = {"schema": "sce"}
    region = mapped_column(sa.Text, primary_key=True)
    endpoint = mapped_column(sa.Text, primary_key=True)
    title_auth_id = mapped_column(sa.LargeBinary, primary_key=True)
    request_kind = mapped_column(sa.LargeBinary, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)


class SceDnasSessions(ProtocolBase):
    __tablename__ = "dnas_sessions"
    __table_args__: ClassVar = {"schema": "sce"}
    token_hash = mapped_column(sa.LargeBinary, primary_key=True)
    region = mapped_column(sa.Text, primary_key=True)
    client_ip = mapped_column(pg.INET, primary_key=True)
    title_id = mapped_column(sa.String, nullable=False)
    challenge = mapped_column(sa.LargeBinary, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class SceDnasTitles(ProtocolBase):
    __tablename__ = "dnas_titles"
    __table_args__: ClassVar = {"schema": "sce"}
    title_id = mapped_column(sa.String, primary_key=True)
    name = mapped_column(sa.Text, nullable=False)
    key_ref = mapped_column(sa.Text, nullable=False)
    sealed_key = mapped_column(sa.LargeBinary, nullable=True)
    token_prefix = mapped_column(sa.String, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class SceMasAccounts(ProtocolBase):
    __tablename__ = "mas_accounts"
    __table_args__: ClassVar = {"schema": "sce"}
    accountid = mapped_column(sa.Integer, primary_key=True)
    username = mapped_column(sa.Text, nullable=False)
    account_grant = mapped_column(sa.Text, nullable=False)
    grant_envelope = mapped_column(sa.Text, nullable=False)
    account_type = mapped_column(sa.Integer, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)
    last_login_at = mapped_column(sa.BigInteger, nullable=False)


class SceMasSessions(ProtocolBase):
    __tablename__ = "mas_sessions"
    __table_args__: ClassVar = {"schema": "sce"}
    token_hash = mapped_column(sa.LargeBinary, primary_key=True)
    accountid = mapped_column(sa.Integer, nullable=False)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    session_key = mapped_column(sa.Text, nullable=False)
    expires_at = mapped_column(sa.BigInteger, nullable=False)


class SceMediusConnections(ProtocolBase):
    __tablename__ = "medius_connections"
    __table_args__: ClassVar = {"schema": "sce"}
    service = mapped_column(sa.Text, primary_key=True)
    connection_id = mapped_column(sa.Text, primary_key=True)
    client_index = mapped_column(sa.Integer, nullable=False)
    state = mapped_column(sa.Text, nullable=False)
    touched_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class SceMlsClans(ProtocolBase):
    __tablename__ = "mls_clans"
    __table_args__: ClassVar = {"schema": "sce"}
    clan_id = mapped_column(sa.Integer, primary_key=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    leader_accountid = mapped_column(sa.Integer, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class SceMlsConnections(ProtocolBase):
    __tablename__ = "mls_connections"
    __table_args__: ClassVar = {"schema": "sce"}
    service = mapped_column(sa.Text, nullable=False)
    token_hash = mapped_column(sa.LargeBinary, nullable=False)
    accountid = mapped_column(sa.Integer, primary_key=True)
    connection_id = mapped_column(sa.Text, nullable=False)
    app_id = mapped_column(sa.BigInteger, nullable=False)


class SceMlsGameWorldPlayers(ProtocolBase):
    __tablename__ = "mls_game_world_players"
    __table_args__: ClassVar = {"schema": "sce"}
    world_id = mapped_column(sa.Integer, nullable=False)
    accountid = mapped_column(sa.Integer, primary_key=True)
    joined_at = mapped_column(sa.BigInteger, nullable=False)


class SceMlsGameWorlds(ProtocolBase):
    __tablename__ = "mls_game_worlds"
    __table_args__: ClassVar = {"schema": "sce"}
    world_id = mapped_column(sa.Integer, primary_key=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    status = mapped_column(sa.Integer, nullable=False)
    host_accountid = mapped_column(sa.Integer, nullable=False)
    min_players = mapped_column(sa.Integer, nullable=False)
    max_players = mapped_column(sa.Integer, nullable=False)
    game_level = mapped_column(sa.Integer, nullable=False)
    player_skill_level = mapped_column(sa.Integer, nullable=False)
    rules_set = mapped_column(sa.Integer, nullable=False)
    gen_field1 = mapped_column(sa.Integer, nullable=False)
    gen_field2 = mapped_column(sa.Integer, nullable=False)
    gen_field3 = mapped_column(sa.Integer, nullable=False)
    game_host_type = mapped_column(sa.Integer, nullable=False)
    attributes = mapped_column(sa.Integer, nullable=False)
    grant_envelope = mapped_column(sa.Text, nullable=False, server_default="")
    game_password = mapped_column(sa.Text, nullable=False)
    player_count = mapped_column(sa.Integer, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class SceMuisAnnouncements(ProtocolBase):
    __tablename__ = "muis_announcements"
    __table_args__: ClassVar = {"schema": "sce"}
    announcement_id = mapped_column(sa.Integer, primary_key=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    body = mapped_column(sa.Text, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class SceMuisClanMembers(ProtocolBase):
    __tablename__ = "muis_clan_members"
    __table_args__: ClassVar = {"schema": "sce"}
    clan_id = mapped_column(sa.Integer, primary_key=True)
    accountid = mapped_column(sa.Integer, primary_key=True)
    joined_at = mapped_column(sa.BigInteger, nullable=False)


class SceMuisClans(ProtocolBase):
    __tablename__ = "muis_clans"
    __table_args__: ClassVar = {"schema": "sce"}
    clanid = mapped_column(sa.Integer, primary_key=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    leader_accountid = mapped_column(sa.BigInteger, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class SceMuisPlayerStats(ProtocolBase):
    __tablename__ = "muis_player_stats"
    __table_args__: ClassVar = {"schema": "sce"}
    accountid = mapped_column(sa.Integer, primary_key=True)
    uya_stats = mapped_column(sa.ARRAY(sa.Integer), nullable=False)
    killzone_stats = mapped_column(sa.ARRAY(sa.Integer), nullable=False)
    updated_at = mapped_column(sa.BigInteger, nullable=False)


class SceMuisUniverses(ProtocolBase):
    __tablename__ = "muis_universes"
    __table_args__: ClassVar = {"schema": "sce"}
    universe_rowid = mapped_column(sa.Integer, primary_key=True)
    app_id = mapped_column(sa.BigInteger, nullable=False)
    universe_id = mapped_column(sa.Integer, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    description = mapped_column(sa.Text, nullable=False)
    endpoint = mapped_column(sa.Text, nullable=False)
    port = mapped_column(sa.Integer, nullable=False)
    svo_url = mapped_column(sa.Text, nullable=False)
    extended_info = mapped_column(sa.Text, nullable=False)
    max_users = mapped_column(sa.Integer, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)


class SceNpAccounts(ProtocolBase):
    __tablename__ = "np_accounts"
    __table_args__: ClassVar = {"schema": "sce"}
    user_id = mapped_column(sa.BigInteger, primary_key=True)
    npid = mapped_column(sa.String, nullable=False)
    contact_budget = mapped_column(sa.Integer, nullable=False)
    contact_cost = mapped_column(sa.Integer, nullable=False)
    grant_envelope = mapped_column(sa.Text, nullable=False)
    account_grant = mapped_column(sa.Text, nullable=False)
    online_name = mapped_column(sa.String, nullable=False)
    avatar_url = mapped_column(sa.Text, nullable=False)
    email = mapped_column(sa.String, nullable=False)
    email_check = mapped_column(sa.String, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    last_login_at = mapped_column(sa.DateTime(timezone=True), nullable=True)


class SceNpRelationships(ProtocolBase):
    __tablename__ = "np_relationships"
    __table_args__: ClassVar = {"schema": "sce"}
    sender = mapped_column(sa.BigInteger, primary_key=True)
    recipient = mapped_column(sa.BigInteger, primary_key=True)
    blocked = mapped_column(sa.Boolean, nullable=False)


class SceNpSessions(ProtocolBase):
    __tablename__ = "np_sessions"
    __table_args__: ClassVar = {"schema": "sce"}
    user_id = mapped_column(sa.BigInteger, primary_key=True)
    connection_id = mapped_column(sa.Text, nullable=False)
    client_ip = mapped_column(pg.INET, nullable=False)
    udp_port = mapped_column(sa.Integer, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class SceNpWorlds(ProtocolBase):
    __tablename__ = "np_worlds"
    __table_args__: ClassVar = {"schema": "sce"}
    com_id = mapped_column(sa.String, primary_key=True)
    server_id = mapped_column(sa.Integer, primary_key=True)
    world_id = mapped_column(sa.BigInteger, primary_key=True)


class SceSvoAccounts(ProtocolBase):
    __tablename__ = "svo_accounts"
    __table_args__: ClassVar = {"schema": "sce"}
    account_id = mapped_column(sa.BigInteger, primary_key=True)
    app_id = mapped_column(sa.Integer, nullable=False)
    name = mapped_column(sa.String, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class SceSvoSessions(ProtocolBase):
    __tablename__ = "svo_sessions"
    __table_args__: ClassVar = {"schema": "sce"}
    key_hash = mapped_column(sa.LargeBinary, primary_key=True)
    account_id = mapped_column(sa.BigInteger, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
