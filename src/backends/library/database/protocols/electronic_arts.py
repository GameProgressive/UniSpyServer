from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class EaCncContent(ProtocolBase):
    __tablename__ = "cnc_content"
    __table_args__: ClassVar = {"schema": "ea"}
    path = mapped_column(sa.Text, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)
    last_modified = mapped_column(sa.Text, nullable=False)


class EaCncLadderReports(ProtocolBase):
    __tablename__ = "cnc_ladder_reports"
    __table_args__: ClassVar = {"schema": "ea"}
    report_id = mapped_column(sa.BigInteger, primary_key=True)
    gamename = mapped_column(sa.Text, nullable=False)
    received_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    source_ip = mapped_column(pg.INET, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)


class EaCrysis2TelemetryFiles(ProtocolBase):
    __tablename__ = "crysis2_telemetry_files"
    __table_args__: ClassVar = {"schema": "ea"}
    file_id = mapped_column(sa.Text, primary_key=True)
    payload = mapped_column(sa.LargeBinary, nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class EaCrysis2TelemetryUploads(ProtocolBase):
    __tablename__ = "crysis2_telemetry_uploads"
    __table_args__: ClassVar = {"schema": "ea"}
    upload_id = mapped_column(sa.Uuid, primary_key=True)
    file_id = mapped_column(sa.Text, nullable=False)
    received_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    metadata_ = mapped_column("metadata", pg.JSONB, nullable=False)
    payload = mapped_column(sa.LargeBinary, nullable=False)


class EaCrysis2Webdata(ProtocolBase):
    __tablename__ = "crysis2_webdata"
    __table_args__: ClassVar = {"schema": "ea"}
    name = mapped_column(sa.Text, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)


class EaFeslAccounts(ProtocolBase):
    __tablename__ = "fesl_accounts"
    __table_args__: ClassVar = {"schema": "ea"}
    user_id = mapped_column(sa.BigInteger, primary_key=True)
    account_profile_id = mapped_column(sa.BigInteger, nullable=False)
    login = mapped_column(sa.Text, nullable=False)
    email = mapped_column(sa.Text, nullable=False)
    grant_envelope = mapped_column(sa.Text, nullable=False, server_default="")
    account_grant = mapped_column(sa.Text, nullable=False)
    display_name = mapped_column(sa.Text, nullable=False)
    country = mapped_column(sa.Text, nullable=False)
    country_description = mapped_column(sa.Text, nullable=False)
    parental_email = mapped_column(sa.Text, nullable=False)
    third_party_mail_flag = mapped_column(sa.SmallInteger, nullable=False)
    dob_day = mapped_column(sa.SmallInteger, nullable=True)
    dob_month = mapped_column(sa.SmallInteger, nullable=True)
    dob_year = mapped_column(sa.Integer, nullable=True)
    zip_code = mapped_column(sa.Text, nullable=False)
    gender = mapped_column(sa.Text, nullable=False)
    ea_mail_flag = mapped_column(sa.SmallInteger, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)


class EaFeslEntitlements(ProtocolBase):
    __tablename__ = "fesl_entitlements"
    __table_args__: ClassVar = {"schema": "ea"}
    user_id = mapped_column(sa.BigInteger, primary_key=True)
    entitlement_id = mapped_column(sa.Text, primary_key=True)
    entitlement_tag = mapped_column(sa.Text, nullable=False)
    status = mapped_column(sa.Text, nullable=False)
    group_name = mapped_column(sa.Text, nullable=False)
    product_catalog = mapped_column(sa.Text, nullable=False)
    product_id = mapped_column(sa.Text, nullable=False)
    expires = mapped_column(sa.Boolean, nullable=False)
    grant_start_date = mapped_column(sa.Text, nullable=False)
    grant_end_date = mapped_column(sa.Text, nullable=False)
    attributes = mapped_column(pg.JSONB, nullable=False)


class EaFeslGameFeatures(ProtocolBase):
    __tablename__ = "fesl_game_features"
    __table_args__: ClassVar = {"schema": "ea"}
    user_id = mapped_column(sa.BigInteger, primary_key=True)
    game_feature_id = mapped_column(sa.Text, primary_key=True)
    status = mapped_column(sa.Integer, nullable=False)
    entitlement_expiration_days = mapped_column(sa.Integer, nullable=False)
    entitlement_expiration_date = mapped_column(sa.Text, nullable=False)
    message = mapped_column(sa.Text, nullable=False)


class EaFeslGrants(ProtocolBase):
    __tablename__ = "fesl_grants"
    __table_args__: ClassVar = {"schema": "ea"}
    token_hash = mapped_column(sa.String, primary_key=True)
    user_id = mapped_column(sa.BigInteger, nullable=False)
    profile_id = mapped_column(sa.BigInteger, nullable=False)
    expires_at = mapped_column(sa.BigInteger, nullable=False)


class EaFeslPersonas(ProtocolBase):
    __tablename__ = "fesl_personas"
    __table_args__: ClassVar = {"schema": "ea"}
    profile_id = mapped_column(sa.BigInteger, primary_key=True)
    user_id = mapped_column(sa.BigInteger, nullable=False)
    name = mapped_column(sa.Text, nullable=False)


class EaFeslSessions(ProtocolBase):
    __tablename__ = "fesl_sessions"
    __table_args__: ClassVar = {"schema": "ea"}
    connection_id = mapped_column(sa.Text, primary_key=True)
    sequence = mapped_column(sa.BigInteger, nullable=False)
    user_id = mapped_column(sa.BigInteger, nullable=True)
    profile_id = mapped_column(sa.BigInteger, nullable=True)
    lkey = mapped_column(sa.Text, nullable=True)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class EaFeslTitleData(ProtocolBase):
    __tablename__ = "fesl_title_data"
    __table_args__: ClassVar = {"schema": "ea"}
    domain = mapped_column(sa.Text, primary_key=True)
    min_ping_sites_to_ping = mapped_column(sa.Integer, nullable=False)
    ping_sites = mapped_column(pg.JSONB, nullable=False)
    telemetry_token = mapped_column(sa.Text, nullable=False)
    telemetry_enabled = mapped_column(sa.Text, nullable=False)
    telemetry_disabled = mapped_column(sa.Text, nullable=False)
    telemetry_filters = mapped_column(sa.Text, nullable=False)


class EaTheaterGames(ProtocolBase):
    __tablename__ = "theater_games"
    __table_args__: ClassVar = {"schema": "ea"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    owner = mapped_column(sa.Text, nullable=False)
    fields = mapped_column(pg.JSONB, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class EaTheaterPlayers(ProtocolBase):
    __tablename__ = "theater_players"
    __table_args__: ClassVar = {"schema": "ea"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    pid = mapped_column(sa.Text, primary_key=True)
    owner = mapped_column(sa.Text, nullable=False)
    fields = mapped_column(pg.JSONB, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
