from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class DwcDls1Content(ProtocolBase):
    __tablename__ = "dls1_content"
    __table_args__: ClassVar = {"schema": "dwc"}
    environment = mapped_column(sa.Text, primary_key=True)
    gamecd = mapped_column(sa.Text, primary_key=True)
    filename = mapped_column(sa.Text, primary_key=True)
    description = mapped_column(sa.Text, nullable=False)
    attr1 = mapped_column(sa.Text, nullable=False)
    attr2 = mapped_column(sa.Text, nullable=False)
    attr3 = mapped_column(sa.Text, nullable=False)
    starts_at = mapped_column(sa.BigInteger, nullable=True)
    ends_at = mapped_column(sa.BigInteger, nullable=True)
    asset_size = mapped_column(sa.Integer, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)


class DwcDls1Policies(ProtocolBase):
    __tablename__ = "dls1_policies"
    __table_args__: ClassVar = {"schema": "dwc"}
    environment = mapped_column(sa.Text, primary_key=True)
    gamecd = mapped_column(sa.Text, primary_key=True)
    selection_mode = mapped_column(sa.Text, nullable=False)
    force_single_count = mapped_column(sa.Boolean, nullable=False)
    account_grant = mapped_column(sa.Text, nullable=True)
    grant_envelope = mapped_column(sa.Text, nullable=True)
    enabled = mapped_column(sa.Boolean, nullable=False)


class DwcGamestats2Bans(ProtocolBase):
    __tablename__ = "gamestats2_bans"
    __table_args__: ClassVar = {"schema": "dwc"}
    title = mapped_column(sa.Text, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    region_mask = mapped_column(sa.BigInteger, primary_key=True)
    reason = mapped_column(sa.Text, nullable=True)
    updated_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGamestats2Challenges(ProtocolBase):
    __tablename__ = "gamestats2_challenges"
    __table_args__: ClassVar = {"schema": "dwc"}
    title = mapped_column(sa.Text, primary_key=True)
    endpoint = mapped_column(sa.Text, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    lease_id = mapped_column(sa.Text, nullable=False)
    expires_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGamestats2Rankings(ProtocolBase):
    __tablename__ = "gamestats2_rankings"
    __table_args__: ClassVar = {"schema": "dwc"}
    title = mapped_column(sa.Text, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    category = mapped_column(sa.Integer, primary_key=True)
    region = mapped_column(sa.BigInteger, nullable=False)
    score = mapped_column(sa.Integer, nullable=False)
    data = mapped_column(sa.LargeBinary, nullable=False)
    updated_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGamestats2Titles(ProtocolBase):
    __tablename__ = "gamestats2_titles"
    __table_args__: ClassVar = {"schema": "dwc"}
    gamename = mapped_column(sa.Text, primary_key=True)
    ranking_key = mapped_column(sa.String, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    updated_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGtsBattle(ProtocolBase):
    __tablename__ = "gts_battle"
    __table_args__: ClassVar = {"schema": "dwc"}
    generation = mapped_column(sa.SmallInteger, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    rank = mapped_column(sa.SmallInteger, primary_key=True)
    room = mapped_column(sa.SmallInteger, primary_key=True)
    wins = mapped_column(sa.SmallInteger, nullable=False)
    position = mapped_column(sa.SmallInteger, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    leader = mapped_column(sa.LargeBinary, nullable=True)
    led_at = mapped_column(sa.DateTime(timezone=True), nullable=True)


class DwcGtsHistory(ProtocolBase):
    __tablename__ = "gts_history"
    __table_args__: ClassVar = {"schema": "dwc"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    trade_id = mapped_column(sa.BigInteger, nullable=False)
    generation = mapped_column(sa.SmallInteger, nullable=False)
    pid = mapped_column(sa.BigInteger, nullable=False)
    partner_pid = mapped_column(sa.BigInteger, nullable=True)
    action = mapped_column(sa.Text, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGtsPending(ProtocolBase):
    __tablename__ = "gts_pending"
    criteria = mapped_column(pg.ARRAY(sa.Integer), nullable=False)
    country = mapped_column(sa.Integer, nullable=False)
    __table_args__: ClassVar = {"schema": "dwc"}
    generation = mapped_column(sa.SmallInteger, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    exchange = mapped_column(sa.Boolean, primary_key=True)
    trade_id = mapped_column(sa.BigInteger, nullable=True)
    body = mapped_column(sa.LargeBinary, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGtsProfiles(ProtocolBase):
    __tablename__ = "gts_profiles"
    __table_args__: ClassVar = {"schema": "dwc"}
    generation = mapped_column(sa.SmallInteger, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=True)
    last_search = mapped_column(sa.BigInteger, nullable=True)
    updated_at = mapped_column(sa.BigInteger, nullable=False)


class DwcGtsRecords(ProtocolBase):
    __tablename__ = "gts_records"
    criteria = mapped_column(pg.ARRAY(sa.Integer), nullable=False)
    country = mapped_column(sa.Integer, nullable=False)
    original = mapped_column(sa.LargeBinary, nullable=True)
    traded_at = mapped_column(sa.BigInteger, nullable=True)
    __table_args__: ClassVar = {"schema": "dwc"}
    trade_id = mapped_column(sa.BigInteger, primary_key=True)
    generation = mapped_column(sa.SmallInteger, nullable=False)
    pid = mapped_column(sa.BigInteger, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    deposited_at = mapped_column(sa.BigInteger, nullable=False)
    exchanged = mapped_column(sa.Boolean, nullable=False)
    locked_by = mapped_column(sa.BigInteger, nullable=True)
    locked_until = mapped_column(sa.BigInteger, nullable=True)


class DwcMkwActive(ProtocolBase):
    __tablename__ = "mkw_active"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    competition_id = mapped_column(sa.Integer, nullable=False)
    region = mapped_column(sa.Text, primary_key=True)
    language = mapped_column(sa.Text, primary_key=True)
    course_id = mapped_column(sa.Integer, nullable=False)
    event_id = mapped_column(sa.Integer, nullable=False)
    active_from = mapped_column(sa.BigInteger, nullable=False)
    active_until = mapped_column(sa.BigInteger, nullable=True)


class DwcMkwCompetitions(ProtocolBase):
    __tablename__ = "mkw_competitions"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    competition_id = mapped_column(sa.Integer, primary_key=True)
    rkc_payload = mapped_column(sa.LargeBinary, nullable=False)
    rkc_source = mapped_column(sa.Text, nullable=False)
    max_time_ms = mapped_column(sa.Integer, nullable=False)


class DwcMkwContests(ProtocolBase):
    __tablename__ = "mkw_contests"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    region_id = mapped_column(sa.BigInteger, primary_key=True)
    course_id = mapped_column(sa.BigInteger, primary_key=True)
    contest_message = mapped_column(sa.Text, nullable=False)
    special_message = mapped_column(sa.Text, nullable=False)
    ghosts = mapped_column(pg.JSONB, nullable=False)


class DwcMkwDownloads(ProtocolBase):
    __tablename__ = "mkw_downloads"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    file_name = mapped_column(sa.Text, primary_key=True)
    payload = mapped_column(sa.LargeBinary, nullable=False)
    content_type = mapped_column(sa.Text, nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcMkwLocalizations(ProtocolBase):
    __tablename__ = "mkw_localizations"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    competition_id = mapped_column(sa.Integer, primary_key=True)
    region = mapped_column(sa.Text, primary_key=True)
    language = mapped_column(sa.Text, primary_key=True)
    details = mapped_column(pg.JSONB, nullable=False)


class DwcMkwRankings(ProtocolBase):
    __tablename__ = "mkw_rankings"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    region_id = mapped_column(sa.BigInteger, primary_key=True)
    course_id = mapped_column(sa.BigInteger, primary_key=True)
    event_id = mapped_column(sa.BigInteger, primary_key=True)
    profile_id = mapped_column(sa.BigInteger, primary_key=True)
    time_ms = mapped_column(sa.BigInteger, nullable=False)
    user_data = mapped_column(sa.LargeBinary, nullable=False)
    ghost_file = mapped_column(sa.BigInteger, nullable=True)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcMkwRegions(ProtocolBase):
    __tablename__ = "mkw_regions"
    __table_args__: ClassVar = {"schema": "dwc"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    region_id = mapped_column(sa.BigInteger, primary_key=True)
    region_name = mapped_column(sa.Text, nullable=False)


class DwcNasAccounts(ProtocolBase):
    __tablename__ = "nas_accounts"
    __table_args__: ClassVar = {"schema": "dwc"}
    userid = mapped_column(sa.BigInteger, primary_key=True)
    grant_envelope = mapped_column(sa.Text, nullable=True)
    account_grant = mapped_column(sa.Text, nullable=True)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcNasLogins(ProtocolBase):
    __tablename__ = "nas_logins"
    __table_args__: ClassVar = {"schema": "dwc"}
    token_hash = mapped_column(sa.String, primary_key=True)
    userid = mapped_column(sa.BigInteger, nullable=False)
    profileid = mapped_column(sa.BigInteger, nullable=False)
    gamecd = mapped_column(sa.String, nullable=False)
    gsbrcd = mapped_column(sa.String, nullable=True)
    ip_address = mapped_column(pg.INET, nullable=True)
    devtime = mapped_column(sa.Text, nullable=True)
    login_day = mapped_column(sa.Integer, nullable=True)
    issued_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcNasProfiles(ProtocolBase):
    __tablename__ = "nas_profiles"
    __table_args__: ClassVar = {"schema": "dwc"}
    userid = mapped_column(sa.BigInteger, primary_key=True)
    gsbrcd = mapped_column(sa.String, primary_key=True)
    macadr = mapped_column(sa.Text, nullable=True)
    apinfo = mapped_column(sa.Text, nullable=True)
    csnum = mapped_column(sa.Text, nullable=True)
    cfc = mapped_column(sa.Text, nullable=True)
    bssid = mapped_column(sa.Text, nullable=True)
    birth = mapped_column(sa.Text, nullable=True)
    region = mapped_column(sa.Text, nullable=True)
    sdkver = mapped_column(sa.Text, nullable=True)
    makercd = mapped_column(sa.Text, nullable=True)
    unitcd = mapped_column(sa.Text, nullable=True)
    lang = mapped_column(sa.Text, nullable=True)
    devtime = mapped_column(sa.Text, nullable=True)
    devname = mapped_column(sa.Text, nullable=True)
    ingamesn = mapped_column(sa.Text, nullable=True)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcPkmnGamesyncPlayers(ProtocolBase):
    __tablename__ = "pkmn_gamesync_players"
    __table_args__: ClassVar = {"schema": "dwc"}
    gsid = mapped_column(sa.Text, primary_key=True)
    owner_id = mapped_column(sa.Text, nullable=False)
    status = mapped_column(sa.SmallInteger, nullable=False)
    rom_code = mapped_column(sa.Integer, nullable=True)
    language_code = mapped_column(sa.Integer, nullable=True)
    dream_world = mapped_column(sa.Integer, nullable=False)
    uploaded_save = mapped_column(sa.LargeBinary, nullable=True)
    download_payload = mapped_column(sa.LargeBinary, nullable=True)
    memory_link_payload = mapped_column(sa.LargeBinary, nullable=True)
    sleepy_bitlist = mapped_column(sa.LargeBinary, nullable=True)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcPkmnGamesyncSessions(ProtocolBase):
    __tablename__ = "pkmn_gamesync_sessions"
    __table_args__: ClassVar = {"schema": "dwc"}
    token_digest = mapped_column(sa.LargeBinary, primary_key=True)
    owner_id = mapped_column(sa.Text, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcPkmnPlazaProfiles(ProtocolBase):
    __tablename__ = "pkmn_plaza_profiles"
    __table_args__: ClassVar = {"schema": "dwc"}
    pid = mapped_column(sa.BigInteger, primary_key=True)
    data = mapped_column(sa.LargeBinary, nullable=False)


class DwcPkmnPlazaRuntime(ProtocolBase):
    __tablename__ = "pkmn_plaza_runtime"
    __table_args__: ClassVar = {"schema": "dwc"}
    singleton = mapped_column(sa.Boolean, primary_key=True, server_default=sa.true())
    schedule = mapped_column(sa.LargeBinary, nullable=False)
    vip = mapped_column(sa.LargeBinary, nullable=False)
    questionnaire = mapped_column(sa.LargeBinary, nullable=False)


class DwcPkmnPlazaSubmissions(ProtocolBase):
    __tablename__ = "pkmn_plaza_submissions"
    __table_args__: ClassVar = {"schema": "dwc"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    pid = mapped_column(sa.Integer, nullable=False)
    request_context = mapped_column(sa.LargeBinary, nullable=False)
    serial = mapped_column(sa.Integer, nullable=False)
    question = mapped_column(sa.Integer, nullable=False)
    answer = mapped_column(sa.Integer, nullable=False)
    ot = mapped_column(sa.BigInteger, nullable=False)
    gender = mapped_column(sa.Integer, nullable=False)
    country = mapped_column(sa.Integer, nullable=False)
    region = mapped_column(sa.Integer, nullable=False)
    submitted_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcPkmnTerminalGallery(ProtocolBase):
    __tablename__ = "pkmn_terminal_gallery"
    __table_args__: ClassVar = {"schema": "dwc"}
    serial = mapped_column(sa.BigInteger, primary_key=True)
    kind = mapped_column(sa.Text, nullable=False)
    pid = mapped_column(sa.BigInteger, nullable=False)
    category = mapped_column(sa.BigInteger, nullable=False)
    data = mapped_column(sa.LargeBinary, nullable=False)


class DwcPkmnTerminalVideos(ProtocolBase):
    __tablename__ = "pkmn_terminal_videos"
    __table_args__: ClassVar = {"schema": "dwc"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    serial = mapped_column(sa.BigInteger, nullable=False)
    gen = mapped_column(sa.SmallInteger, nullable=False)
    pid = mapped_column(sa.BigInteger, nullable=False)
    header = mapped_column(sa.LargeBinary, nullable=False)
    data = mapped_column(sa.LargeBinary, nullable=False)
    signature = mapped_column(sa.LargeBinary, nullable=False)
    metagame = mapped_column(sa.SmallInteger, nullable=False)
    country = mapped_column(sa.SmallInteger, nullable=False)
    region = mapped_column(sa.SmallInteger, nullable=False)
    party = mapped_column(sa.ARRAY(sa.Integer), nullable=False)
    views = mapped_column(sa.BigInteger, nullable=False)
    saves = mapped_column(sa.BigInteger, nullable=False)
    popularity = mapped_column(sa.Double, nullable=False)
    observed_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcPkmnTrainerPeriods(ProtocolBase):
    __tablename__ = "pkmn_trainer_periods"
    __table_args__: ClassVar = {"schema": "dwc"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    starts_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    ends_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    record_types = mapped_column(sa.ARRAY(sa.SmallInteger), nullable=False)


class DwcPkmnTrainerScores(ProtocolBase):
    __tablename__ = "pkmn_trainer_scores"
    __table_args__: ClassVar = {"schema": "dwc"}
    period = mapped_column(sa.BigInteger, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    trainer_class = mapped_column(sa.SmallInteger, nullable=False)
    birth_month = mapped_column(sa.SmallInteger, nullable=False)
    species = mapped_column(sa.Integer, nullable=False)
    record_type = mapped_column(sa.SmallInteger, primary_key=True)
    score = mapped_column(sa.BigInteger, nullable=False)


class DwcPkmnWrapperTokens(ProtocolBase):
    __tablename__ = "pkmn_wrapper_tokens"
    __table_args__: ClassVar = {"schema": "dwc"}
    path = mapped_column(sa.Text, primary_key=True)
    pid = mapped_column(sa.BigInteger, primary_key=True)
    token = mapped_column(sa.String, nullable=False)
    expires_at = mapped_column(sa.BigInteger, nullable=False)


class DwcWappAssets(ProtocolBase):
    __tablename__ = "wapp_assets"
    __table_args__: ClassVar = {"schema": "dwc"}
    path = mapped_column(sa.Text, primary_key=True)
    content_type = mapped_column(sa.Text, nullable=False)
    etag = mapped_column(sa.Text, nullable=False)
    last_modified = mapped_column(sa.DateTime(timezone=True), nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcWc24Accounts(ProtocolBase):
    __tablename__ = "wc24_accounts"
    __table_args__: ClassVar = {"schema": "dwc"}
    mlid = mapped_column(sa.Text, primary_key=True)
    account_grant = mapped_column(sa.Text, nullable=False)
    grant_envelope = mapped_column(sa.Text, nullable=False)
    mlchkid_hash = mapped_column(sa.Text, nullable=False)
    disabled = mapped_column(sa.Boolean, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcWc24DownloadContent(ProtocolBase):
    __tablename__ = "wc24_download_content"
    __table_args__: ClassVar = {"schema": "dwc"}
    content_key = mapped_column(sa.Text, primary_key=True)
    content_type = mapped_column(sa.Text, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    etag = mapped_column(sa.Text, nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class DwcWc24DownloadTasks(ProtocolBase):
    __tablename__ = "wc24_download_tasks"
    __table_args__: ClassVar = {"schema": "dwc"}
    task_id = mapped_column(sa.Text, primary_key=True)
    content_key = mapped_column(sa.Text, nullable=False)
    owner_mlid = mapped_column(sa.Text, nullable=True)
    settings = mapped_column(pg.JSONB, nullable=False)


class DwcWc24Mail(ProtocolBase):
    __tablename__ = "wc24_mail"
    __table_args__: ClassVar = {"schema": "dwc"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    sender_mlid = mapped_column(sa.Text, nullable=False)
    recipient_mlid = mapped_column(sa.Text, nullable=False)
    message_id = mapped_column(sa.Text, nullable=True)
    metadata_ = mapped_column("metadata", pg.JSONB, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    delivered_at = mapped_column(sa.DateTime(timezone=True), nullable=True)
