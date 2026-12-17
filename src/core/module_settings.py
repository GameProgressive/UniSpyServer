"""Built-in protocol defaults. None delegates to the protocol implementation."""

from pydantic import BaseModel, ConfigDict, Field


class Options(BaseModel):
    model_config = ConfigDict(
        extra="forbid", hide_input_in_errors=True, coerce_numbers_to_str=True
    )

    def __repr_args__(self):
        # Module options may contain credentials.
        return ()


class ActivisionTonyHawkOptions(Options):
    pass


class ActivisionSettings(Options):
    tony_hawk: ActivisionTonyHawkOptions = Field(
        default_factory=ActivisionTonyHawkOptions
    )


class BiowareNeverwinterNightsMasterOptions(Options):
    availability_ttl_secs: int | None = None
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
    neverwinter_nights_master: BiowareNeverwinterNightsMasterOptions = Field(
        default_factory=BiowareNeverwinterNightsMasterOptions
    )


class CommonRelayOptions(Options):
    api_url: str | None = None
    config: str | None = None
    nat_host: str | None = None
    qr_host: str | None = None
    signing_key: str | None = None


class CommonUrsOptions(Options):
    advertise_ip: str | None = None
    allow_private_http: bool | None = None
    api_url: str | None = None
    bind_ip: str | None = None
    bytes_per_sec: str | None = None
    enabled: bool | None = None
    max_packet_size: int | None = 2048
    max_participants: int | None = 8
    max_sessions: int | None = 4096
    node_id: str | None = None
    packets_per_sec: str | None = None
    port_end: int | None = None
    port_start: int | None = 31000
    region: str | None = None
    session_bytes_per_sec: str | None = None
    session_packets_per_sec: str | None = None
    session_ttl_secs: int | None = 120
    api_token: str | None = None


class CommonSslEdgeOptions(Options):
    allow_legacy: bool | None = None
    client_hello_timeout_secs: int | None = None
    drain_grace_secs: int | None = None
    enabled: bool | None = None
    handshake_timeout_secs: int | None = None
    idle_timeout_secs: int | None = None
    max_connections: int | None = None
    max_http_bytes: int | None = None
    sce_dnas_upstream_addr: str | None = None
    upstream_addr: str | None = None
    upstream_connect_timeout_secs: int | None = None
    upstream_proxy_protocol: str | None = None
    write_timeout_secs: int | None = None


class CommonPublicApiOptions(Options):
    service_token: str | None = None


class CommonSettings(Options):
    relay: CommonRelayOptions = Field(default_factory=CommonRelayOptions)
    urs: CommonUrsOptions = Field(default_factory=CommonUrsOptions)
    ssl_edge: CommonSslEdgeOptions = Field(default_factory=CommonSslEdgeOptions)
    public_api: CommonPublicApiOptions = Field(default_factory=CommonPublicApiOptions)


class NintendoWifiConnectionDls1Options(Options):
    environment: str | None = None
    internal_token: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    public_url: str | None = None
    require_title_policy: str | None = None


class NintendoWifiConnectionGeneralOptions(Options):
    services: str | None = None


class NintendoWifiConnectionGameStats2Options(Options):
    admin_allowed_ips: str | None = None
    challenge_ttl_secs: int | None = None
    environment: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    titles: str | None = None


class NintendoWifiConnectionMarioKartWiiRaceOptions(Options):
    download_game_id: str | None = None
    internal_token: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class NintendoWifiConnectionNintendoAuthenticationServerOptions(Options):
    dls1_host: str | None = None
    login_retention_secs: int | None = None
    max_requests_per_sec_per_ip: str | None = None
    node_header: str | None = None
    profanity_file: str | None = None
    profanity_terms: str | None = None
    remote_auth_issuer: str | None = None
    remote_auth_token_ttl_secs: int | None = None
    require_password: str | None = None


class NintendoWifiConnectionPokemonGameSyncOptions(Options):
    allow_overwrite_uploaded_save: str | None = None
    allow_player_version_mismatch: str | None = None
    basic_auth_header: str | None = None
    clear_download_payload_on_wake: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    sleepy_bitlist_hex: str | None = None
    worldbattle_mode: str | None = None


class NintendoWifiConnectionPokemonGlobalTerminalGen4Options(Options):
    max_requests_per_sec_per_ip: str | None = None


class NintendoWifiConnectionPokemonGlobalTerminalGen5Options(Options):
    max_requests_per_sec_per_ip: str | None = None


class NintendoWifiConnectionPokemonGlobalTradeStationOptions(Options):
    fled_after_secs: int | None = None
    info_mode: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    result_mode: str | None = None
    wrapper_token_ttl_secs: int | None = None
    gen4_key: str | None = None
    gen5_key: str | None = None


class NintendoWifiConnectionPokemonPlazaOptions(Options):
    internal_token: str | None = None
    key: str | None = None
    max_requests_per_sec_per_ip: str | None = None
    wrapper_token_ttl_secs: int | None = None


class NintendoWifiConnectionPokemonValidationOptions(Options):
    max_requests_per_sec_per_ip: str | None = None
    response_tail_hex: str | None = None
    signature_hex: str | None = None


class NintendoWifiConnectionWappOptions(Options):
    internal_token: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class NintendoWifiConnectionWiiConnect24Options(Options):
    hash_key: str | None = None
    internal_token: str | None = None
    mail_interval_minutes: str | None = None
    max_requests_per_sec_per_ip: str | None = None


class NintendoWifiConnectionRemoteAuthOptions(Options):
    token_ttl_secs: int | None = None


class NintendoWifiConnectionSettings(Options):
    dls1: NintendoWifiConnectionDls1Options = Field(
        default_factory=NintendoWifiConnectionDls1Options
    )
    nintendo_wifi_connection: NintendoWifiConnectionGeneralOptions = Field(
        default_factory=NintendoWifiConnectionGeneralOptions
    )
    game_stats_2: NintendoWifiConnectionGameStats2Options = Field(
        default_factory=NintendoWifiConnectionGameStats2Options
    )
    mario_kart_wii_race: NintendoWifiConnectionMarioKartWiiRaceOptions = Field(
        default_factory=NintendoWifiConnectionMarioKartWiiRaceOptions
    )
    nintendo_authentication_server: NintendoWifiConnectionNintendoAuthenticationServerOptions = Field(
        default_factory=NintendoWifiConnectionNintendoAuthenticationServerOptions
    )
    pokemon_game_sync: NintendoWifiConnectionPokemonGameSyncOptions = Field(
        default_factory=NintendoWifiConnectionPokemonGameSyncOptions
    )
    pokemon_global_terminal_gen4: NintendoWifiConnectionPokemonGlobalTerminalGen4Options = Field(
        default_factory=NintendoWifiConnectionPokemonGlobalTerminalGen4Options
    )
    pokemon_global_terminal_gen5: NintendoWifiConnectionPokemonGlobalTerminalGen5Options = Field(
        default_factory=NintendoWifiConnectionPokemonGlobalTerminalGen5Options
    )
    pokemon_global_trade_station: NintendoWifiConnectionPokemonGlobalTradeStationOptions = Field(
        default_factory=NintendoWifiConnectionPokemonGlobalTradeStationOptions
    )
    pokemon_plaza: NintendoWifiConnectionPokemonPlazaOptions = Field(
        default_factory=NintendoWifiConnectionPokemonPlazaOptions
    )
    pokemon_validation: NintendoWifiConnectionPokemonValidationOptions = Field(
        default_factory=NintendoWifiConnectionPokemonValidationOptions
    )
    wapp: NintendoWifiConnectionWappOptions = Field(
        default_factory=NintendoWifiConnectionWappOptions
    )
    wii_connect_24: NintendoWifiConnectionWiiConnect24Options = Field(
        default_factory=NintendoWifiConnectionWiiConnect24Options
    )
    remote_auth: NintendoWifiConnectionRemoteAuthOptions = Field(
        default_factory=NintendoWifiConnectionRemoteAuthOptions
    )


class ElectronicArtsBlazeRedirectorOptions(Options):
    allow_legacy: bool | None = None
    max_frame_bytes: int | None = 1048576
    server_instance_host: str | None = None
    server_instance_port: int | None = None
    server_instance_secure: str | None = None


class ElectronicArtsCommandAndConquerManglerOptions(Options):
    pass


class ElectronicArtsCommandAndConquerMatchbotOptions(Options):
    cdkey: str | None = None
    game: str | None = None
    groupid: str | None = None
    nick: str | None = None
    peerchat: str | None = None
    profileid: str | None = None
    secret_key: str | None = None


class ElectronicArtsCommandAndConquerOnlineOptions(Options):
    ladder_game: str | None = None


class ElectronicArtsCrysis2Options(Options):
    anticheat_key_hex: str | None = None
    anticheat_salt_hex: str | None = None
    datapatch_cvars: str | None = None
    datapatch_key_hex: str | None = None
    datapatch_salt_hex: str | None = None
    max_upload_bytes: int | None = None


class ElectronicArtsGeneralOptions(Options):
    services: str | None = None


class ElectronicArtsFeslOptions(Options):
    activity_timeout_secs: int | None = None
    allow_legacy: bool | None = None
    client_subdomain: str | None = None
    domain: str | None = None
    gamespy_namespaceid: str | None = None
    gamespy_partnerid: str | None = None
    login_crypto_private_key_file: str | None = None
    messenger_host: str | None = None
    messenger_port: int | None = None
    remote_auth_issuer: str | None = None
    remote_auth_token_ttl_secs: int | None = None
    server_subdomain: str | None = None
    theater_client_port: int | None = None
    theater_host: str | None = None
    theater_server_port: int | None = None
    tls: str | None = None


class ElectronicArtsTheaterOptions(Options):
    activity_timeout_secs: int | None = None


class ElectronicArtsSettings(Options):
    blaze_redirector: ElectronicArtsBlazeRedirectorOptions = Field(
        default_factory=ElectronicArtsBlazeRedirectorOptions
    )
    command_and_conquer_mangler: ElectronicArtsCommandAndConquerManglerOptions = Field(
        default_factory=ElectronicArtsCommandAndConquerManglerOptions
    )
    command_and_conquer_matchbot: ElectronicArtsCommandAndConquerMatchbotOptions = (
        Field(default_factory=ElectronicArtsCommandAndConquerMatchbotOptions)
    )
    command_and_conquer_online: ElectronicArtsCommandAndConquerOnlineOptions = Field(
        default_factory=ElectronicArtsCommandAndConquerOnlineOptions
    )
    crysis_2: ElectronicArtsCrysis2Options = Field(
        default_factory=ElectronicArtsCrysis2Options
    )
    electronic_arts: ElectronicArtsGeneralOptions = Field(
        default_factory=ElectronicArtsGeneralOptions
    )
    fesl: ElectronicArtsFeslOptions = Field(default_factory=ElectronicArtsFeslOptions)
    theater: ElectronicArtsTheaterOptions = Field(
        default_factory=ElectronicArtsTheaterOptions
    )


class GamespyAtlasOptions(Options):
    rules_directory: str | None = None
    ffa_place_keys: str | None = None


class GamespyQrOptions(Options):
    query_probe: bool | None = False


class GamespyServerBrowserOptions(Options):
    geoip_database: str | None = None


class GamespyGpcmOptions(Options):
    signing_key: str | None = None


class GamespyAccountWebOptions(Options):
    max_requests_per_sec_per_ip: int | None = 1
    reminder_cooldown_secs: int | None = 300


class GamespyArcadeOptions(Options):
    ra3_ratings: str | None = None
    room_key: str | None = None


class GamespyAuthOptions(Options):
    key: str | None = None
    public_key: str | None = None


class GamespyBfmcOptions(Options):
    gamename: str | None = None
    namespace_id: str | None = None
    notifications: str | None = None
    signing_key: str | None = None


class GamespyBrigadesOptions(Options):
    internal_token: str | None = None


class GamespyDirect2gameOptions(Options):
    pass


class GamespyNatNegotiationOptions(Options):
    mode: str | None = "auto"
    public_ip: str | None = None


class GamespyPatchTrackingOptions(Options):
    pass


class GamespySakeOptions(Options):
    file_max_upload_bytes: int | None = 33554432
    file_owner_quota_bytes: int | None = 268435456
    file_require_session: str | None = None


class GamespyWebservicesOptions(Options):
    tls: str | None = None
    allow_legacy: bool | None = None


class GamespyChatOptions(Options):
    operator_ids: str | None = ""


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
    nat_negotiation: GamespyNatNegotiationOptions = Field(
        default_factory=GamespyNatNegotiationOptions
    )
    patch_tracking: GamespyPatchTrackingOptions = Field(
        default_factory=GamespyPatchTrackingOptions
    )
    sake: GamespySakeOptions = Field(default_factory=GamespySakeOptions)
    webservices: GamespyWebservicesOptions = Field(
        default_factory=GamespyWebservicesOptions
    )
    chat: GamespyChatOptions = Field(default_factory=GamespyChatOptions)
    gamestats: GamespyGamestatsOptions = Field(default_factory=GamespyGamestatsOptions)
    partner_auth: GamespyPartnerAuthOptions = Field(
        default_factory=GamespyPartnerAuthOptions
    )


class SonyComputerEntertainmentDmeOptions(Options):
    address: str | None = None
    nat_address: str | None = None
    nat_port: int | None = None
    port: str | None = None
    server_version: str | None = None
    udp_address: str | None = None
    udp_port: int | None = None


class SonyComputerEntertainmentMediusAuthenticationServerOptions(Options):
    auto_create_accounts: str | None = None
    mls_address: str | None = None
    mls_port: int | None = None
    nat_address: str | None = None
    nat_port: int | None = None
    ps3_hello_file: str | None = None
    server_version: str | None = None
    session_ttl_secs: int | None = None
    users: str | None = None
    users_file: str | None = None


class SonyComputerEntertainmentMediusOptions(Options):
    rsa_d: str | None = None
    rsa_n: str | None = None


class SonyComputerEntertainmentMediusLobbyServerOptions(Options):
    address: str | None = None
    channels: str | None = None
    dme_address: str | None = None
    dme_port: int | None = None
    location_name: str | None = None
    nat_address: str | None = None
    nat_port: int | None = None
    policy_file: str | None = None
    port: str | None = None
    server_version: str | None = None


class SonyComputerEntertainmentMediusUniverseInformationServerOptions(Options):
    http_token: str | None = None
    max_users: str | None = None
    mum_address: str | None = None
    mum_port: int | None = None
    svo_url: str | None = None


class SonyComputerEntertainmentNpOptions(Options):
    seed_servers: str | None = None


class SonyComputerEntertainmentDynamicNetworkAuthenticationSystemOptions(Options):
    admin_token: str | None = None
    material_file: str | None = None
    sig_token_prefix: str | None = None
    master_seed_file: str | None = None


class SonyComputerEntertainmentGeneralOptions(Options):
    services: str | None = None


class SonyComputerEntertainmentSvoOptions(Options):
    domain: str | None = None
    motd: str | None = None


class SonyComputerEntertainmentSettings(Options):
    dme: SonyComputerEntertainmentDmeOptions = Field(
        default_factory=SonyComputerEntertainmentDmeOptions
    )
    medius_authentication_server: SonyComputerEntertainmentMediusAuthenticationServerOptions = Field(
        default_factory=SonyComputerEntertainmentMediusAuthenticationServerOptions
    )
    medius: SonyComputerEntertainmentMediusOptions = Field(
        default_factory=SonyComputerEntertainmentMediusOptions
    )
    medius_lobby_server: SonyComputerEntertainmentMediusLobbyServerOptions = Field(
        default_factory=SonyComputerEntertainmentMediusLobbyServerOptions
    )
    medius_universe_information_server: SonyComputerEntertainmentMediusUniverseInformationServerOptions = Field(
        default_factory=SonyComputerEntertainmentMediusUniverseInformationServerOptions
    )
    np: SonyComputerEntertainmentNpOptions = Field(
        default_factory=SonyComputerEntertainmentNpOptions
    )
    dynamic_network_authentication_system: SonyComputerEntertainmentDynamicNetworkAuthenticationSystemOptions = Field(
        default_factory=SonyComputerEntertainmentDynamicNetworkAuthenticationSystemOptions
    )
    sony_computer_entertainment: SonyComputerEntertainmentGeneralOptions = Field(
        default_factory=SonyComputerEntertainmentGeneralOptions
    )
    svo: SonyComputerEntertainmentSvoOptions = Field(
        default_factory=SonyComputerEntertainmentSvoOptions
    )


class Team17Team17ContentOptions(Options):
    pass


class Team17Settings(Options):
    team17_content: Team17Team17ContentOptions = Field(
        default_factory=Team17Team17ContentOptions
    )


class ProtocolSettings(Options):
    activision: ActivisionSettings = Field(default_factory=ActivisionSettings)
    bioware: BiowareSettings = Field(default_factory=BiowareSettings)
    common: CommonSettings = Field(default_factory=CommonSettings)
    nintendo_wifi_connection: NintendoWifiConnectionSettings = Field(
        default_factory=NintendoWifiConnectionSettings
    )
    electronic_arts: ElectronicArtsSettings = Field(
        default_factory=ElectronicArtsSettings
    )
    gamespy: GamespySettings = Field(default_factory=GamespySettings)
    sony_computer_entertainment: SonyComputerEntertainmentSettings = Field(
        default_factory=SonyComputerEntertainmentSettings
    )
    team17: Team17Settings = Field(default_factory=Team17Settings)
