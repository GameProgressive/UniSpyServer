from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import mapped_column

from . import ProtocolBase


class GamespyAccountWebLimits(ProtocolBase):
    __tablename__ = "account_web_limits"
    __table_args__: ClassVar = {"schema": "gamespy"}
    client = mapped_column(pg.INET, primary_key=True)
    window_start = mapped_column(sa.DateTime(timezone=True), nullable=False)
    requests = mapped_column(sa.Integer, nullable=False)


class GamespyAccountWebPages(ProtocolBase):
    __tablename__ = "account_web_pages"
    __table_args__: ClassVar = {"schema": "gamespy"}
    path = mapped_column(sa.Text, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)


class GamespyAccountWebQueue(ProtocolBase):
    __tablename__ = "account_web_queue"
    __table_args__: ClassVar = {"schema": "gamespy"}
    request_id = mapped_column(sa.BigInteger, primary_key=True)
    user_id = mapped_column(sa.Integer, nullable=False)
    requested_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyAccountWebReminders(ProtocolBase):
    __tablename__ = "account_web_reminders"
    __table_args__: ClassVar = {"schema": "gamespy"}
    user_id = mapped_column(sa.Integer, primary_key=True)
    next_allowed_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyArcadeArenaEndpoints(ProtocolBase):
    __tablename__ = "arcade_arena_endpoints"
    __table_args__: ClassVar = {"schema": "gamespy"}
    host = mapped_column(sa.Text, primary_key=True)
    ladder_id = mapped_column(sa.BigInteger, primary_key=True)
    atlas_game_id = mapped_column(sa.Integer, nullable=True)
    atlas_version = mapped_column(sa.BigInteger, nullable=True)
    atlas_category = mapped_column(sa.String, nullable=True)


class GamespyArcadeArenaLadders(ProtocolBase):
    __tablename__ = "arcade_arena_ladders"
    __table_args__: ClassVar = {"schema": "gamespy"}
    ladder_id = mapped_column(sa.BigInteger, primary_key=True)
    title = mapped_column(sa.Text, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)


class GamespyArcadeArenaMembers(ProtocolBase):
    __tablename__ = "arcade_arena_members"
    __table_args__: ClassVar = {"schema": "gamespy"}
    team_id = mapped_column(sa.BigInteger, primary_key=True)
    profileid = mapped_column(sa.Integer, primary_key=True)


class GamespyArcadeArenaTeams(ProtocolBase):
    __tablename__ = "arcade_arena_teams"
    __table_args__: ClassVar = {"schema": "gamespy"}
    team_id = mapped_column(sa.BigInteger, primary_key=True)
    ladder_id = mapped_column(sa.BigInteger, nullable=False)
    owner_profileid = mapped_column(sa.Integer, nullable=False)
    title = mapped_column(sa.Text, nullable=False)
    rating = mapped_column(sa.BigInteger, nullable=False)
    wins = mapped_column(sa.Integer, nullable=False)


class GamespyArcadeCrashReports(ProtocolBase):
    __tablename__ = "arcade_crash_reports"
    __table_args__: ClassVar = {"schema": "gamespy"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    received_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    metadata_ = mapped_column("metadata", pg.JSONB, nullable=False)
    content_type = mapped_column(sa.Text, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)


class GamespyArcadeDocuments(ProtocolBase):
    __tablename__ = "arcade_documents"
    __table_args__: ClassVar = {"schema": "gamespy"}
    id = mapped_column(sa.BigInteger, primary_key=True)
    host = mapped_column(sa.Text, nullable=False)
    path = mapped_column(sa.Text, nullable=False)
    query = mapped_column(sa.Text, nullable=False)
    captured_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    content_type = mapped_column(sa.Text, nullable=False)
    cache_control = mapped_column(sa.Text, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    sha256 = mapped_column(sa.LargeBinary, nullable=True)


class GamespyArcadeFilePublications(ProtocolBase):
    __tablename__ = "arcade_file_publications"
    __table_args__: ClassVar = {"schema": "gamespy"}
    file_id = mapped_column(sa.Integer, primary_key=True)
    gamename = mapped_column(sa.Text, primary_key=True)
    title = mapped_column(sa.Text, nullable=False)
    category = mapped_column(sa.Text, nullable=False)
    summary = mapped_column(sa.Text, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    published_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyArcadeProfileImages(ProtocolBase):
    __tablename__ = "arcade_profile_images"
    __table_args__: ClassVar = {"schema": "gamespy"}
    profile_id = mapped_column(sa.Integer, nullable=False)
    public_path = mapped_column(sa.Text, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyArcadeServiceFiles(ProtocolBase):
    __tablename__ = "arcade_service_files"
    __table_args__: ClassVar = {"schema": "gamespy"}
    service_key = mapped_column(sa.Text, primary_key=True)
    name = mapped_column(sa.Text, primary_key=True)
    display_order = mapped_column(sa.Integer, nullable=False)
    mandatory = mapped_column(sa.SmallInteger, nullable=False)
    download_time = mapped_column(sa.SmallInteger, nullable=False)
    content_type = mapped_column(sa.Text, nullable=False)
    body = mapped_column(sa.LargeBinary, nullable=False)
    md5 = mapped_column(sa.Text, nullable=False)


class GamespyArcadeServices(ProtocolBase):
    __tablename__ = "arcade_services"
    __table_args__: ClassVar = {"schema": "gamespy"}
    key = mapped_column(sa.Text, primary_key=True)
    enabled = mapped_column(sa.Boolean, nullable=False)
    product_ids = mapped_column(sa.ARRAY(sa.BigInteger), nullable=True)
    distribution_ids = mapped_column(sa.ARRAY(sa.BigInteger), nullable=False)
    feature_ids = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    detection_modified = mapped_column(sa.BigInteger, nullable=False)
    definition_modified = mapped_column(sa.BigInteger, nullable=False)
    files_modified = mapped_column(sa.BigInteger, nullable=False)
    detection = mapped_column(pg.JSONB, nullable=False)
    definition = mapped_column(pg.JSONB, nullable=False)
    file_set_version = mapped_column(sa.BigInteger, nullable=False)


class GamespyArcadeUserFiles(ProtocolBase):
    __tablename__ = "arcade_user_files"
    __table_args__: ClassVar = {"schema": "gamespy"}
    profile_id = mapped_column(sa.Integer, nullable=False)
    public_path = mapped_column(sa.Text, primary_key=True)
    body = mapped_column(sa.LargeBinary, nullable=False)
    updated_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyBfmcClanMembers(ProtocolBase):
    __tablename__ = "bfmc_clan_members"
    __table_args__: ClassVar = {"schema": "gamespy"}
    clanid = mapped_column(sa.Integer, primary_key=True)
    profileid = mapped_column(sa.Integer, primary_key=True)
    rank = mapped_column(sa.Integer, nullable=False)


class GamespyBfmcClans(ProtocolBase):
    __tablename__ = "bfmc_clans"
    __table_args__: ClassVar = {"schema": "gamespy"}
    clanid = mapped_column(sa.Integer, primary_key=True)
    name = mapped_column(sa.Text, nullable=False)
    tag = mapped_column(sa.Text, nullable=False)
    homepage = mapped_column(sa.Text, nullable=False)
    info = mapped_column(sa.Text, nullable=False)
    region = mapped_column(sa.Integer, nullable=False)
    rating = mapped_column(sa.Integer, nullable=False)
    wins = mapped_column(sa.Integer, nullable=False)
    losses = mapped_column(sa.Integer, nullable=False)
    draws = mapped_column(sa.Integer, nullable=False)
    created_at = mapped_column(sa.BigInteger, nullable=False)


class GamespyBfmcPlayerStats(ProtocolBase):
    __tablename__ = "bfmc_player_stats"
    __table_args__: ClassVar = {"schema": "gamespy"}
    profileid = mapped_column(sa.Integer, primary_key=True)
    score = mapped_column(sa.BigInteger, nullable=False)
    rank = mapped_column(sa.BigInteger, nullable=False)
    pph = mapped_column(sa.BigInteger, nullable=False)
    kills = mapped_column(sa.BigInteger, nullable=False)
    deaths = mapped_column(sa.BigInteger, nullable=False)
    suicides = mapped_column(sa.BigInteger, nullable=False)
    time = mapped_column(sa.BigInteger, nullable=False)
    lavd = mapped_column(sa.BigInteger, nullable=False)
    mavd = mapped_column(sa.BigInteger, nullable=False)
    havd = mapped_column(sa.BigInteger, nullable=False)
    hed = mapped_column(sa.BigInteger, nullable=False)
    pld = mapped_column(sa.BigInteger, nullable=False)
    bod = mapped_column(sa.BigInteger, nullable=False)
    k1 = mapped_column(sa.BigInteger, nullable=False)
    s1 = mapped_column(sa.BigInteger, nullable=False)
    k2 = mapped_column(sa.BigInteger, nullable=False)
    s2 = mapped_column(sa.BigInteger, nullable=False)
    k3 = mapped_column(sa.BigInteger, nullable=False)
    s3 = mapped_column(sa.BigInteger, nullable=False)
    k4 = mapped_column(sa.BigInteger, nullable=False)
    s4 = mapped_column(sa.BigInteger, nullable=False)
    k5 = mapped_column(sa.BigInteger, nullable=False)
    s5 = mapped_column(sa.BigInteger, nullable=False)
    tk = mapped_column(sa.BigInteger, nullable=False)
    medals = mapped_column(sa.BigInteger, nullable=False)
    ttb = mapped_column(sa.BigInteger, nullable=False)
    mv = mapped_column(sa.BigInteger, nullable=False)
    ngp = mapped_column(sa.BigInteger, nullable=False)


class GamespyBrigadesGroups(ProtocolBase):
    __tablename__ = "brigades_groups"
    __table_args__: ClassVar = {"schema": "gamespy"}
    brigade_id = mapped_column(sa.Integer, primary_key=True)
    game_id = mapped_column(sa.Integer, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    tag = mapped_column(sa.Text, nullable=False)
    url = mapped_column(sa.Text, nullable=False)
    creator_id = mapped_column(sa.Integer, nullable=False)
    leader_id = mapped_column(sa.Integer, nullable=False)
    recruiting = mapped_column(sa.Integer, nullable=False)
    motd = mapped_column(sa.Text, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    disbanded_at = mapped_column(sa.DateTime(timezone=True), nullable=True)


class GamespyBrigadesHistory(ProtocolBase):
    __tablename__ = "brigades_history"
    __table_args__: ClassVar = {"schema": "gamespy"}
    entry_id = mapped_column(sa.Integer, primary_key=True)
    brigade_id = mapped_column(sa.Integer, nullable=False)
    actor_id = mapped_column(sa.BigInteger, nullable=False)
    target_id = mapped_column(sa.BigInteger, nullable=False)
    access_level = mapped_column(sa.Integer, nullable=False)
    action = mapped_column(sa.Text, nullable=False)
    notes = mapped_column(sa.Text, nullable=False)
    actor_name = mapped_column(sa.Text, nullable=False)
    target_name = mapped_column(sa.Text, nullable=False)
    match_id = mapped_column(sa.BigInteger, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyBrigadesMembers(ProtocolBase):
    __tablename__ = "brigades_members"
    __table_args__: ClassVar = {"schema": "gamespy"}
    member_id = mapped_column(sa.Integer, primary_key=True)
    brigade_id = mapped_column(sa.Integer, nullable=False)
    role_id = mapped_column(sa.Integer, nullable=False)
    profile_id = mapped_column(sa.Integer, nullable=False)
    nickname = mapped_column(sa.Text, nullable=False)
    title = mapped_column(sa.Text, nullable=False)
    status = mapped_column(sa.Integer, nullable=False)
    added_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyBrigadesMessages(ProtocolBase):
    __tablename__ = "brigades_messages"
    __table_args__: ClassVar = {"schema": "gamespy"}
    message_id = mapped_column(sa.Integer, primary_key=True)
    brigade_id = mapped_column(sa.Integer, nullable=False)
    sender_id = mapped_column(sa.Integer, nullable=False)
    recipient_id = mapped_column(sa.Integer, nullable=False)
    body = mapped_column(sa.Text, nullable=False)
    created_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyBrigadesRoles(ProtocolBase):
    __tablename__ = "brigades_roles"
    __table_args__: ClassVar = {"schema": "gamespy"}
    brigade_id = mapped_column(sa.Integer, primary_key=True)
    role_id = mapped_column(sa.Integer, primary_key=True)
    name = mapped_column(sa.Text, nullable=False)
    is_default = mapped_column(sa.Boolean, nullable=False)
    entitlements = mapped_column(sa.ARRAY(sa.Integer), nullable=False)


class GamespyDirect2gameAccounts(ProtocolBase):
    __tablename__ = "direct2game_accounts"
    __table_args__: ClassVar = {"schema": "gamespy"}
    profile_id = mapped_column(sa.Integer, primary_key=True)
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    account_id = mapped_column(sa.Integer, primary_key=True)
    label = mapped_column(sa.Text, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    valid = mapped_column(sa.Boolean, nullable=False)
    is_default = mapped_column(sa.Boolean, nullable=False)
    status_code = mapped_column(sa.Integer, nullable=False)


class GamespyDirect2gameDownloads(ProtocolBase):
    __tablename__ = "direct2game_downloads"
    __table_args__: ClassVar = {"schema": "gamespy"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    item_id = mapped_column(sa.BigInteger, primary_key=True)
    download_url_id = mapped_column(sa.BigInteger, primary_key=True)
    file_id = mapped_column(sa.BigInteger, nullable=False)
    sequence = mapped_column(sa.Integer, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    asset_type = mapped_column(sa.Text, nullable=False)
    version = mapped_column(sa.Float, nullable=False)
    url = mapped_column(sa.Text, nullable=False)
    headers = mapped_column(pg.JSONB, nullable=False)
    requirement = mapped_column(sa.Text, nullable=False)


class GamespyDirect2gameEntitlements(ProtocolBase):
    __tablename__ = "direct2game_entitlements"
    __table_args__: ClassVar = {"schema": "gamespy"}
    profile_id = mapped_column(sa.Integer, primary_key=True)
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    item_id = mapped_column(sa.BigInteger, primary_key=True)
    quantity = mapped_column(sa.BigInteger, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    licenses = mapped_column(pg.JSONB, nullable=False)
    included_items = mapped_column(sa.ARRAY(sa.BigInteger), nullable=False)
    activation_code = mapped_column(sa.Text, nullable=True)


class GamespyDirect2gameItems(ProtocolBase):
    __tablename__ = "direct2game_items"
    __table_args__: ClassVar = {"schema": "gamespy"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    version = mapped_column(sa.BigInteger, nullable=False)
    region = mapped_column(sa.String, nullable=False)
    access_token = mapped_column(sa.String, nullable=False)
    item_id = mapped_column(sa.BigInteger, primary_key=True)
    external_id = mapped_column(sa.Text, nullable=False)
    name = mapped_column(sa.Text, nullable=False)
    price_cents = mapped_column(sa.BigInteger, nullable=False)
    tax_cents = mapped_column(sa.BigInteger, nullable=False)
    culture_code = mapped_column(sa.String, nullable=False)
    currency_code = mapped_column(sa.String, nullable=False)
    release_date = mapped_column(sa.DateTime(timezone=True), nullable=False)
    file_size_bytes = mapped_column(sa.BigInteger, nullable=False)
    publisher = mapped_column(sa.Text, nullable=False)
    developer = mapped_column(sa.Text, nullable=False)
    summary = mapped_column(sa.Text, nullable=False)
    package_id = mapped_column(sa.BigInteger, nullable=True)
    categories = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    images = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    extensions = mapped_column(pg.JSONB, nullable=False)


class GamespyDirect2gameOrders(ProtocolBase):
    __tablename__ = "direct2game_orders"
    __table_args__: ClassVar = {"schema": "gamespy"}
    root_order_id = mapped_column(sa.String, primary_key=True)
    profile_id = mapped_column(sa.Integer, nullable=False)
    game_id = mapped_column(sa.BigInteger, nullable=False)
    quoted_at = mapped_column(sa.DateTime(timezone=True), nullable=False)
    quote = mapped_column(pg.JSONB, nullable=False)
    quote_status = mapped_column(sa.Integer, nullable=False)
    line_status = mapped_column(sa.ARRAY(sa.Integer), nullable=False)
    purchase = mapped_column(pg.JSONB, nullable=True)
    purchased_at = mapped_column(sa.DateTime(timezone=True), nullable=True)
    purchase_status = mapped_column(sa.Integer, nullable=True)
    owned_ids = mapped_column(sa.ARRAY(sa.BigInteger), nullable=False)


class GamespyDirect2gameOwned(ProtocolBase):
    __tablename__ = "direct2game_owned"
    __table_args__: ClassVar = {"schema": "gamespy"}
    profile_id = mapped_column(sa.Integer, primary_key=True)
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    item_id = mapped_column(sa.BigInteger, primary_key=True)


class GamespyDirect2gameStores(ProtocolBase):
    __tablename__ = "direct2game_stores"
    __table_args__: ClassVar = {"schema": "gamespy"}
    game_id = mapped_column(sa.BigInteger, primary_key=True)
    version = mapped_column(sa.BigInteger, primary_key=True)
    region = mapped_column(sa.String, primary_key=True)
    access_token = mapped_column(sa.String, primary_key=True)
    status_id = mapped_column(sa.Integer, nullable=False)
    extensions = mapped_column(pg.JSONB, nullable=False)


class GamespyLoginTickets(ProtocolBase):
    __tablename__ = "login_tickets"
    __table_args__: ClassVar = {"schema": "gamespy"}
    ticket_hash = mapped_column(sa.Text, primary_key=True)
    profile_id = mapped_column(sa.Integer, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyPeerchatRelayAllocations(ProtocolBase):
    __tablename__ = "peerchat_relay_allocations"
    __table_args__: ClassVar = {"schema": "gamespy"}
    channel = mapped_column(sa.Text, primary_key=True)
    allocation = mapped_column(sa.Text, nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=False)


class GamespyPtCurrentVersions(ProtocolBase):
    __tablename__ = "pt_current_versions"
    __table_args__: ClassVar = {"schema": "gamespy"}
    product_id = mapped_column(sa.Integer, primary_key=True)
    distribution_id = mapped_column(sa.Integer, primary_key=True)
    any_distribution = mapped_column(sa.Boolean, primary_key=True)
    version_unique_id = mapped_column(sa.Text, nullable=False)


class GamespyPtDistributions(ProtocolBase):
    __tablename__ = "pt_distributions"
    __table_args__: ClassVar = {"schema": "gamespy"}
    product_id = mapped_column(sa.Integer, primary_key=True)
    distribution_id = mapped_column(sa.Integer, primary_key=True)
    display_name = mapped_column(sa.Text, nullable=False)
    first_seen = mapped_column(sa.BigInteger, nullable=False)
    last_seen = mapped_column(sa.BigInteger, nullable=False)


class GamespyPtFileMirrors(ProtocolBase):
    __tablename__ = "pt_file_mirrors"
    __table_args__: ClassVar = {"schema": "gamespy"}
    file_id = mapped_column(sa.Integer, primary_key=True)
    gamename = mapped_column(sa.Text, primary_key=True)
    display_order = mapped_column(sa.Integer, primary_key=True)
    name = mapped_column(sa.Text, nullable=False)
    url = mapped_column(sa.Text, nullable=False)


class GamespyPtFiles(ProtocolBase):
    __tablename__ = "pt_files"
    __table_args__: ClassVar = {"schema": "gamespy"}
    file_id = mapped_column(sa.Integer, primary_key=True)
    gamename = mapped_column(sa.Text, primary_key=True)
    description = mapped_column(sa.Text, nullable=False)
    size = mapped_column(sa.Text, nullable=False)


class GamespyPtPatchRoutes(ProtocolBase):
    __tablename__ = "pt_patch_routes"
    __table_args__: ClassVar = {"schema": "gamespy"}
    route_id = mapped_column(sa.BigInteger, primary_key=True)
    product_id = mapped_column(sa.Integer, nullable=False)
    distribution_id = mapped_column(sa.Integer, nullable=False)
    any_distribution = mapped_column(sa.Boolean, nullable=False)
    start_version = mapped_column(sa.Text, nullable=False)
    any_start_version = mapped_column(sa.Boolean, nullable=False)
    end_version = mapped_column(sa.Text, nullable=False)
    mandatory = mapped_column(sa.Boolean, nullable=False)
    file_id = mapped_column(sa.Integer, nullable=True)
    download_url = mapped_column(sa.Text, nullable=True)
    enabled = mapped_column(sa.Boolean, nullable=False)


class GamespyPtProducts(ProtocolBase):
    __tablename__ = "pt_products"
    __table_args__: ClassVar = {"schema": "gamespy"}
    product_id = mapped_column(sa.Integer, primary_key=True)
    gamename = mapped_column(sa.Text, nullable=False)
    display_name = mapped_column(sa.Text, nullable=False)
    enabled = mapped_column(sa.Boolean, nullable=False)
    first_seen = mapped_column(sa.BigInteger, nullable=False)
    last_seen = mapped_column(sa.BigInteger, nullable=False)


class GamespyPtSubscriptions(ProtocolBase):
    __tablename__ = "pt_subscriptions"
    __table_args__: ClassVar = {"schema": "gamespy"}
    user_id = mapped_column(sa.Integer, primary_key=True)
    tier = mapped_column(sa.Integer, nullable=False)
    capabilities = mapped_column(sa.ARRAY(sa.Text), nullable=False)
    feature_ids = mapped_column(sa.ARRAY(sa.BigInteger), nullable=False)
    server_feature_ids = mapped_column(sa.ARRAY(sa.BigInteger), nullable=False)
    expires_at = mapped_column(sa.DateTime(timezone=True), nullable=True)


class GamespyPtUsageEvents(ProtocolBase):
    __tablename__ = "pt_usage_events"
    __table_args__: ClassVar = {"schema": "gamespy"}
    event_id = mapped_column(sa.BigInteger, primary_key=True)
    user_id = mapped_column(sa.Integer, nullable=True)
    product_id = mapped_column(sa.Integer, nullable=False)
    version_unique_id = mapped_column(sa.Text, nullable=False)
    distribution_id = mapped_column(sa.Integer, nullable=False)
    unique_id = mapped_column(sa.Text, nullable=True)
    gamename = mapped_column(sa.Text, nullable=True)
    created_at = mapped_column(sa.BigInteger, nullable=False)
    event_kind = mapped_column(sa.Text, nullable=False)


class GamespyPtUsageHourly(ProtocolBase):
    __tablename__ = "pt_usage_hourly"
    __table_args__: ClassVar = {"schema": "gamespy"}
    bucket_start = mapped_column(sa.BigInteger, primary_key=True)
    product_id = mapped_column(sa.Integer, primary_key=True)
    version_unique_id = mapped_column(sa.Text, primary_key=True)
    distribution_id = mapped_column(sa.Integer, primary_key=True)
    installs = mapped_column(sa.BigInteger, nullable=False)
    upgrades = mapped_column(sa.BigInteger, nullable=False)
    uses = mapped_column(sa.BigInteger, nullable=False)


class GamespyPtUsageState(ProtocolBase):
    __tablename__ = "pt_usage_state"
    __table_args__: ClassVar = {"schema": "gamespy"}
    product_id = mapped_column(sa.Integer, primary_key=True)
    user_identity = mapped_column(sa.Text, primary_key=True)
    current_version = mapped_column(sa.Text, nullable=False)
    current_distribution_id = mapped_column(sa.Integer, nullable=False)
    first_seen = mapped_column(sa.BigInteger, nullable=False)
    last_seen = mapped_column(sa.BigInteger, nullable=False)


class GamespyPtVersions(ProtocolBase):
    __tablename__ = "pt_versions"
    __table_args__: ClassVar = {"schema": "gamespy"}
    product_id = mapped_column(sa.Integer, primary_key=True)
    version_unique_id = mapped_column(sa.Text, primary_key=True)
    display_name = mapped_column(sa.Text, nullable=False)
    internal = mapped_column(sa.Boolean, nullable=False)
    first_seen = mapped_column(sa.BigInteger, nullable=False)
    last_seen = mapped_column(sa.BigInteger, nullable=False)
