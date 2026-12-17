"""Typed module settings. Services may mount only the sections they use."""

from pydantic import BaseModel, ConfigDict, Field


class Options(BaseModel):
    model_config = ConfigDict(
        extra="forbid", hide_input_in_errors=True, coerce_numbers_to_str=True
    )

    def __repr_args__(self):
        # Module options may contain credentials.
        return ()


class ActivisionThOptions(Options):
    bind: str | None = None


class ActivisionSettings(Options):
    th: ActivisionThOptions = Field(default_factory=ActivisionThOptions)


class BiowareNwmasterOptions(Options):
    availability_ttl_secs: int | None = None
    bind: str | None = None
    bind_extra: str | None = None
    game_version: str | None = None
    max_availabilities: str | None = None
    max_presence: str | None = None
    max_servers: str | None = None
    motd: str | None = None
    server_ttl_secs: int | None = None
    unregistered_presence_ttl_secs: int | None = None
    creation_key_file: str | None = None
    accounts: str | None = None


class BiowareSettings(Options):
    nwmaster: BiowareNwmasterOptions = Field(default_factory=BiowareNwmasterOptions)


class CommonRelayOptions(Options):
    api_url: str | None = None
    config: str | None = None
    nat_host: str | None = None
    qr_host: str | None = None
    signing_key: str | None = None


class CommonUrsOptions(Options):
    advertise_ip: str | None = None
    allow_private_http: bool | None = None
    api_bind: str | None = None
    api_url: str | None = None
    bind_ip: str | None = None
    bytes_per_sec: str | None = None
    enabled: bool | None = None
    max_packet_size: int | None = None
    max_participants: int | None = None
    max_sessions: int | None = None
    node_id: str | None = None
    packets_per_sec: str | None = None
    port_end: int | None = None
    port_start: int | None = None
    region: str | None = None
    session_bytes_per_sec: str | None = None
    session_packets_per_sec: str | None = None
    session_ttl_secs: int | None = None
    api_token: str | None = None


class CommonSslEdgeOptions(Options):
    allow_legacy: bool | None = None
    bind_addr: str | None = None
    cert_file: str | None = None
    client_hello_timeout_secs: int | None = None
    drain_grace_secs: int | None = None
    enabled: bool | None = None
    gamespy_cert_file: str | None = None
    gamespy_key_file: str | None = None
    handshake_timeout_secs: int | None = None
    host_certs: str | None = None
    idle_timeout_secs: int | None = None
    key_file: str | None = None
    max_connections: int | None = None
    max_http_bytes: int | None = None
    modern_cert_file: str | None = None
    modern_host_certs: str | None = None
    modern_key_file: str | None = None
    nds_cert_file: str | None = None
    nds_key_file: str | None = None
    sce_dnas_cert_file: str | None = None
    sce_dnas_key_file: str | None = None
    sce_dnas_upstream_addr: str | None = None
    tls_record_cert_file: str | None = None
    tls_record_key_file: str | None = None
    upstream_addr: str | None = None
    upstream_connect_timeout_secs: int | None = None
    upstream_proxy_protocol: str | None = None
    write_timeout_secs: int | None = None


class CommonPublicApiOptions(Options):
    bind: str | None = None
    service_token: str | None = None


class CommonSettings(Options):
    relay: CommonRelayOptions = Field(default_factory=CommonRelayOptions)
    urs: CommonUrsOptions = Field(default_factory=CommonUrsOptions)
    ssl_edge: CommonSslEdgeOptions = Field(default_factory=CommonSslEdgeOptions)
    public_api: CommonPublicApiOptions = Field(default_factory=CommonPublicApiOptions)


class DwcDls1Options(Options):
    bind: str | None = None
    environment: str | None = None
    internal_token: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    public_url: str | None = None
    require_title_policy: str | None = None


class DwcDwcOptions(Options):
    bind_ip: str | None = None
    services: str | None = None


class DwcDwcGamestats2Options(Options):
    admin_allowed_ips: str | None = None
    bind: str | None = None
    challenge_ttl_secs: int | None = None
    environment: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    titles: str | None = None


class DwcMkwRaceOptions(Options):
    bind: str | None = None
    download_game_id: str | None = None
    internal_token: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class DwcNasOptions(Options):
    bind: str | None = None
    dls1_host: str | None = None
    login_retention_secs: int | None = None
    max_requests_per_sec_per_ip: str | None = None
    node_header: str | None = None
    profanity_file: str | None = None
    profanity_terms: str | None = None
    remote_auth_issuer: str | None = None
    remote_auth_token_ttl_secs: int | None = None
    require_password: str | None = None


class DwcPkmnGamesyncOptions(Options):
    allow_overwrite_uploaded_save: str | None = None
    allow_player_version_mismatch: str | None = None
    basic_auth_header: str | None = None
    bind: str | None = None
    clear_download_payload_on_wake: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    sleepy_bitlist_hex: str | None = None
    worldbattle_mode: str | None = None


class DwcPkmnGlobalTerminalGen4Options(Options):
    bind: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class DwcPkmnGlobalTerminalGen5Options(Options):
    bind: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class DwcPkmnGtsOptions(Options):
    bind: str | None = None
    fled_after_secs: int | None = None
    info_mode: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    result_mode: str | None = None
    wrapper_token_ttl_secs: int | None = None
    gen4_key: str | None = None
    gen5_key: str | None = None


class DwcPkmnPlazaOptions(Options):
    bind: str | None = None
    internal_token: str | None = None
    key: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    wrapper_token_ttl_secs: int | None = None


class DwcPkmnVldtOptions(Options):
    bind: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    response_tail_hex: str | None = None
    signature_hex: str | None = None


class DwcWappOptions(Options):
    bind: str | None = None
    internal_token: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class DwcWiiconnect24Options(Options):
    bind: str | None = None
    hash_key: str | None = None
    internal_token: str | None = None
    mail_interval_minutes: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class DwcRemoteAuthOptions(Options):
    token_ttl_secs: int | None = None


class DwcSettings(Options):
    dls1: DwcDls1Options = Field(default_factory=DwcDls1Options)
    dwc: DwcDwcOptions = Field(default_factory=DwcDwcOptions)
    dwc_gamestats2: DwcDwcGamestats2Options = Field(
        default_factory=DwcDwcGamestats2Options
    )
    mkw_race: DwcMkwRaceOptions = Field(default_factory=DwcMkwRaceOptions)
    nas: DwcNasOptions = Field(default_factory=DwcNasOptions)
    pkmn_gamesync: DwcPkmnGamesyncOptions = Field(
        default_factory=DwcPkmnGamesyncOptions
    )
    pkmn_global_terminal_gen4: DwcPkmnGlobalTerminalGen4Options = Field(
        default_factory=DwcPkmnGlobalTerminalGen4Options
    )
    pkmn_global_terminal_gen5: DwcPkmnGlobalTerminalGen5Options = Field(
        default_factory=DwcPkmnGlobalTerminalGen5Options
    )
    pkmn_gts: DwcPkmnGtsOptions = Field(default_factory=DwcPkmnGtsOptions)
    pkmn_plaza: DwcPkmnPlazaOptions = Field(default_factory=DwcPkmnPlazaOptions)
    pkmn_vldt: DwcPkmnVldtOptions = Field(default_factory=DwcPkmnVldtOptions)
    wapp: DwcWappOptions = Field(default_factory=DwcWappOptions)
    wiiconnect24: DwcWiiconnect24Options = Field(default_factory=DwcWiiconnect24Options)
    remote_auth: DwcRemoteAuthOptions = Field(default_factory=DwcRemoteAuthOptions)


class EaBlazeRedirectorOptions(Options):
    allow_legacy: bool | None = None
    bind: str | None = None
    max_frame_bytes: int | None = None
    server_instance_host: str | None = None
    server_instance_port: int | None = None
    server_instance_secure: str | None = None
    tls_cert_file: str | None = None
    tls_key_file: str | None = None


class EaCncManglerOptions(Options):
    bind: str | None = None


class EaCncMatchbotOptions(Options):
    cdkey: str | None = None
    game: str | None = None
    groupid: str | None = None
    nick: str | None = None
    peerchat: str | None = None
    profileid: str | None = None
    secret_key: str | None = None


class EaCncOnlineOptions(Options):
    bind: str | None = None
    ladder_bind: str | None = None
    ladder_game: str | None = None


class EaCrysis2Options(Options):
    anticheat_key_hex: str | None = None
    anticheat_salt_hex: str | None = None
    bind: str | None = None
    datapatch_cvars: str | None = None
    datapatch_key_hex: str | None = None
    datapatch_salt_hex: str | None = None
    max_upload_bytes: int | None = None


class EaEaOptions(Options):
    services: str | None = None


class EaFeslOptions(Options):
    activity_timeout_secs: int | None = None
    allow_legacy: bool | None = None
    client_bind: str | None = None
    client_binds: str | None = None
    client_subdomain: str | None = None
    domain: str | None = None
    gamespy_namespaceid: str | None = None
    gamespy_partnerid: str | None = None
    login_crypto_private_key_file: str | None = None
    messenger_host: str | None = None
    messenger_port: int | None = None
    remote_auth_issuer: str | None = None
    remote_auth_token_ttl_secs: int | None = None
    server_bind: str | None = None
    server_binds: str | None = None
    server_subdomain: str | None = None
    theater_client_port: int | None = None
    theater_host: str | None = None
    theater_server_port: int | None = None
    tls: str | None = None
    tls_cert_file: str | None = None
    tls_key_file: str | None = None


class EaTheaterOptions(Options):
    activity_timeout_secs: int | None = None
    client_bind: str | None = None
    client_binds: str | None = None
    server_bind: str | None = None
    server_binds: str | None = None


class EaSettings(Options):
    blaze_redirector: EaBlazeRedirectorOptions = Field(
        default_factory=EaBlazeRedirectorOptions
    )
    cnc_mangler: EaCncManglerOptions = Field(default_factory=EaCncManglerOptions)
    cnc_matchbot: EaCncMatchbotOptions = Field(default_factory=EaCncMatchbotOptions)
    cnc_online: EaCncOnlineOptions = Field(default_factory=EaCncOnlineOptions)
    crysis2: EaCrysis2Options = Field(default_factory=EaCrysis2Options)
    ea: EaEaOptions = Field(default_factory=EaEaOptions)
    fesl: EaFeslOptions = Field(default_factory=EaFeslOptions)
    theater: EaTheaterOptions = Field(default_factory=EaTheaterOptions)


class GamespyAtlasOptions(Options):
    rules_directory: str | None = None
    ffa_place_keys: str | None = None


class GamespyQrOptions(Options):
    query_probe: bool | None = None


class GamespyServerBrowserOptions(Options):
    geoip_database: str | None = None


class GamespyGpcmOptions(Options):
    signing_key: str | None = None


class GamespyAccountWebOptions(Options):
    bind: str | None = None
    max_requests_per_sec_per_ip: int | None = None
    reminder_cooldown_secs: int | None = None


class GamespyArcadeOptions(Options):
    bind: str | None = None
    ra3_ratings: str | None = None
    room_key: str | None = None


class GamespyAuthOptions(Options):
    key: str | None = None
    public_key: str | None = None


class GamespyBfmcOptions(Options):
    bind: str | None = None
    gamename: str | None = None
    namespace_id: str | None = None
    notifications: str | None = None
    signing_key: str | None = None


class GamespyBrigadesOptions(Options):
    bind: str | None = None
    internal_token: str | None = None


class GamespyDirect2gameOptions(Options):
    bind: str | None = None


class GamespyNatnegOptions(Options):
    mode: str | None = None
    public_ip: str | None = None


class GamespyPtOptions(Options):
    bind: str | None = None


class GamespySakeOptions(Options):
    file_max_upload_bytes: int | None = None
    file_owner_quota_bytes: int | None = None
    file_require_session: str | None = None


class GamespyWebservicesOptions(Options):
    tls: str | None = None
    tls_cert_file: str | None = None
    tls_key_file: str | None = None
    allow_legacy: bool | None = None


class GamespyChatOptions(Options):
    operator_ids: str | None = None


class GamespyGamestatsOptions(Options):
    keys_file: str | None = None


class GamespyPartnerAuthOptions(Options):
    resolver_issuer: str | None = None
    resolver_request_key_id: str | None = None
    resolver_request_private_key: str | None = None
    resolver_response_key_id: str | None = None
    resolver_response_private_key: str | None = None
    source_ip: str | None = None
    source_port: int | None = None


class GamespySettings(Options):
    atlas: GamespyAtlasOptions = Field(default_factory=GamespyAtlasOptions)
    qr: GamespyQrOptions = Field(default_factory=GamespyQrOptions)
    server_browser: GamespyServerBrowserOptions = Field(
        default_factory=GamespyServerBrowserOptions
    )
    gpcm: GamespyGpcmOptions = Field(default_factory=GamespyGpcmOptions)
    account_web: GamespyAccountWebOptions = Field(
        default_factory=GamespyAccountWebOptions
    )
    arcade: GamespyArcadeOptions = Field(default_factory=GamespyArcadeOptions)
    auth: GamespyAuthOptions = Field(default_factory=GamespyAuthOptions)
    bfmc: GamespyBfmcOptions = Field(default_factory=GamespyBfmcOptions)
    brigades: GamespyBrigadesOptions = Field(default_factory=GamespyBrigadesOptions)
    direct2game: GamespyDirect2gameOptions = Field(
        default_factory=GamespyDirect2gameOptions
    )
    natneg: GamespyNatnegOptions = Field(default_factory=GamespyNatnegOptions)
    pt: GamespyPtOptions = Field(default_factory=GamespyPtOptions)
    sake: GamespySakeOptions = Field(default_factory=GamespySakeOptions)
    webservices: GamespyWebservicesOptions = Field(
        default_factory=GamespyWebservicesOptions
    )
    chat: GamespyChatOptions = Field(default_factory=GamespyChatOptions)
    gamestats: GamespyGamestatsOptions = Field(default_factory=GamespyGamestatsOptions)
    partner_auth: GamespyPartnerAuthOptions = Field(
        default_factory=GamespyPartnerAuthOptions
    )


class SceDmeOptions(Options):
    address: str | None = None
    bind: str | None = None
    nat_address: str | None = None
    nat_bind: str | None = None
    nat_port: int | None = None
    port: str | None = None
    server_version: str | None = None
    udp_address: str | None = None
    udp_bind: str | None = None
    udp_port: int | None = None


class SceMasOptions(Options):
    auto_create_accounts: str | None = None
    bind: str | None = None
    mls_address: str | None = None
    mls_port: int | None = None
    nat_address: str | None = None
    nat_port: int | None = None
    ps3_hello_file: str | None = None
    server_version: str | None = None
    session_ttl_secs: int | None = None
    users: str | None = None
    users_file: str | None = None


class SceMediusOptions(Options):
    rsa_d: str | None = None
    rsa_n: str | None = None


class SceMlsOptions(Options):
    address: str | None = None
    bind: str | None = None
    channels: str | None = None
    dme_address: str | None = None
    dme_port: int | None = None
    location_name: str | None = None
    nat_address: str | None = None
    nat_port: int | None = None
    policy_file: str | None = None
    port: str | None = None
    server_version: str | None = None


class SceMuisOptions(Options):
    bind: str | None = None
    http_bind: str | None = None
    http_token: str | None = None
    max_users: str | None = None
    mum_address: str | None = None
    mum_port: int | None = None
    svo_url: str | None = None


class SceNpOptions(Options):
    bind: str | None = None
    seed_servers: str | None = None
    tls_cert: str | None = None
    tls_key: str | None = None
    udp_bind: str | None = None


class SceSceDnasOptions(Options):
    admin_token: str | None = None
    bind: str | None = None
    material_file: str | None = None
    sig_token_prefix: str | None = None
    master_seed_file: str | None = None


class SceSceOptions(Options):
    services: str | None = None


class SceSvoOptions(Options):
    bind: str | None = None
    bind_extra: str | None = None
    domain: str | None = None
    motd: str | None = None


class SceSettings(Options):
    dme: SceDmeOptions = Field(default_factory=SceDmeOptions)
    mas: SceMasOptions = Field(default_factory=SceMasOptions)
    medius: SceMediusOptions = Field(default_factory=SceMediusOptions)
    mls: SceMlsOptions = Field(default_factory=SceMlsOptions)
    muis: SceMuisOptions = Field(default_factory=SceMuisOptions)
    np: SceNpOptions = Field(default_factory=SceNpOptions)
    sce_dnas: SceSceDnasOptions = Field(default_factory=SceSceDnasOptions)
    sce: SceSceOptions = Field(default_factory=SceSceOptions)
    svo: SceSvoOptions = Field(default_factory=SceSvoOptions)


class Team17Team17ContentOptions(Options):
    bind: str | None = None


class Team17Settings(Options):
    team17_content: Team17Team17ContentOptions = Field(
        default_factory=Team17Team17ContentOptions
    )


class ProtocolSettings(Options):
    activision: ActivisionSettings = Field(default_factory=ActivisionSettings)
    bioware: BiowareSettings = Field(default_factory=BiowareSettings)
    common: CommonSettings = Field(default_factory=CommonSettings)
    dwc: DwcSettings = Field(default_factory=DwcSettings)
    ea: EaSettings = Field(default_factory=EaSettings)
    gamespy: GamespySettings = Field(default_factory=GamespySettings)
    sce: SceSettings = Field(default_factory=SceSettings)
    team17: Team17Settings = Field(default_factory=Team17Settings)
