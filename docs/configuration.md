# UniSpy configuration

Run `python3 docker/configure.py` from a fresh checkout. Offline packages use `python3 configure.py`. For existing deployments, back up the old files, stop the services and add `--upgrade` before recreating containers. Keep the database password in sync with `docker/compose/.env`.

The installer preserves signing keys and database credentials. Previous JSON documents with options are archived under `common/legacy-settings/` before cleanup. This archive can contain secrets. Review custom settings against the source defaults before restarting, particularly GameSpy operator IDs, TLS endpoints and relay limits. Archived options are never loaded at startup.

## Runtime files

* `common/config/backend.json` holds PostgreSQL settings and the public IP check.
* `frontend.json` holds the backend endpoint. Module JSON files contain listener definitions.
* `logging.json` and `unittest.json` contain logging and test behavior.
* Protocol defaults live in `src/core/module_settings.py`. The names below refer to Python fields such as `CONFIG.gamespy.chat.operator_ids`. Change the corresponding model default and rebuild. Container launch values live in `src/core/deployments.py` and take precedence. JSON options are rejected.
* `src/core/credentials.py` lists the credential files. Write each value directly to its file with mode 0600. Keep credentials outside version control. The backend shares PCM signing keys with GameSpy PCM and the URS token with NATNEG. Keep port 8080 restricted to trusted frontends.
* The CI runner injects disposable fixtures for isolated tests. Production services never load those fixtures.

## Listener addresses and startup

Keep each active listener's configured `server_id` unique across devices and protocols. A second live claim returns HTTP 409. See [service lifecycle](architecture.md#10-service-lifecycle) for renewal and release rules.

Each file in `common/config/` declares fixed listeners under `servers`. Edit
`listening_address` and `listening_port` in the named entry. Keep the UUID and
registration name stable. The filename selects the protocol except for
`PublicAPI`, which uses the public_api protocol in common.json.

| File | Listeners |
| --- | --- |
| gamespy.json | Core GameSpy, PT, Arcade, BFMC, AccountWeb, Brigades, Direct2Game, URS and QUICRelay |
| electronic_arts.json | FESL, Theater, CNC, Crysis 2 and Blaze |
| sony_computer_entertainment.json | Medius, DNAS, SVO and NP |
| nintendo_wifi_connection.json | Nintendo and Pokémon services |
| bioware.json, activision.json, team17.json | NWMaster, TonyHawk and Team17 |
| common.json | PublicAPI |

Each protocol starts its own named listeners from `applications/server_launcher.py`.
Compose selects containers. Adding JSON entries does not start services.
See [deployment examples](protocols-compose.md) for separate platform hosts.
CNCMangler also occupies the three UDP ports following its base port. URS
and NATNEG allocate session ports from separate pools.

Compose mounts module files read-only. Keep published ports in sync when
editing JSON. Container defaults expose the loopback administration listeners
inside their respective networks and resolve the Mangler interface. These
adjustments do not change ports. QUIC relay and player CLI or role files can
still specify explicit tunnel endpoints.

## Shared frontend TLS identity

All frontend TLS and QUIC listeners use the fixed certificate and RSA key in
`src/frontends/library/network/tls/identity.py`. Installation and startup never
generate or rotate them. File-based TLS APIs receive temporary copies of the
same bytes. No certificate mounts are needed. TLS enablement remains specific
to each listener.

The key is distributed to players. Any player can impersonate a listener using
this identity. Keep GameSpy login signing keys, backend credentials and player
transport keys separate. The self-signed certificate expires on 2050-01-01.

## Protocol index

| Internal parser identifier | Python field or credential file |
| --- | --- |
| `UNISPY_ACCOUNT_WEB_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.gamespy.account_web.max_requests_per_sec_per_ip` |
| `UNISPY_ACCOUNT_WEB_REMINDER_COOLDOWN_SECS` | `CONFIG.gamespy.account_web.reminder_cooldown_secs` |
| `UNISPY_ARCADE_RA3_RATINGS` | `CONFIG.gamespy.arcade.ra3_ratings` |
| `UNISPY_ARCADE_ROOM_KEY` | `common/credentials/gamespy/arcade.room_key` |
| `UNISPY_AUTH_KEY` | `CONFIG.gamespy.auth.key` |
| `UNISPY_AUTH_PUBLIC_KEY` | `CONFIG.gamespy.auth.public_key` |
| `UNISPY_BFMC_GAMENAME` | `CONFIG.gamespy.bfmc.gamename` |
| `UNISPY_BFMC_NAMESPACE_ID` | `CONFIG.gamespy.bfmc.namespace_id` |
| `UNISPY_BFMC_NOTIFICATIONS` | `CONFIG.gamespy.bfmc.notifications` |
| `UNISPY_BLAZE_REDIRECTOR_ALLOW_LEGACY` | `CONFIG.electronic_arts.blaze_redirector.allow_legacy` |
| `UNISPY_BLAZE_REDIRECTOR_MAX_FRAME_BYTES` | `CONFIG.electronic_arts.blaze_redirector.max_frame_bytes` |
| `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_HOST` | `CONFIG.electronic_arts.blaze_redirector.server_instance_host` |
| `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_PORT` | `CONFIG.electronic_arts.blaze_redirector.server_instance_port` |
| `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_SECURE` | `CONFIG.electronic_arts.blaze_redirector.server_instance_secure` |
| `UNISPY_BRIGADES_INTERNAL_TOKEN` | `CONFIG.gamespy.brigades.internal_token` |
| `UNISPY_CNC_MATCHBOT_CDKEY` | `common/credentials/ea_matchbot/cnc_matchbot.cdkey` |
| `UNISPY_CNC_MATCHBOT_GAME` | `CONFIG.electronic_arts.command_and_conquer_matchbot.game` |
| `UNISPY_CNC_MATCHBOT_GROUPID` | `CONFIG.electronic_arts.command_and_conquer_matchbot.groupid` |
| `UNISPY_CNC_MATCHBOT_NICK` | `CONFIG.electronic_arts.command_and_conquer_matchbot.nick` |
| `UNISPY_CNC_MATCHBOT_PEERCHAT` | `CONFIG.electronic_arts.command_and_conquer_matchbot.peerchat` |
| `UNISPY_CNC_MATCHBOT_PROFILEID` | `CONFIG.electronic_arts.command_and_conquer_matchbot.profileid` |
| `UNISPY_CNC_MATCHBOT_SECRET_KEY` | `common/credentials/ea_matchbot/cnc_matchbot.secret_key` |
| `UNISPY_CNC_ONLINE_LADDER_GAME` | `CONFIG.electronic_arts.command_and_conquer_online.ladder_game` |
| `UNISPY_CRYSIS2_ANTICHEAT_KEY_HEX` | `common/credentials/ea/crysis2.anticheat_key_hex` |
| `UNISPY_CRYSIS2_ANTICHEAT_SALT_HEX` | `common/credentials/ea/crysis2.anticheat_salt_hex` |
| `UNISPY_CRYSIS2_DATAPATCH_CVARS` | `CONFIG.electronic_arts.crysis_2.datapatch_cvars` |
| `UNISPY_CRYSIS2_DATAPATCH_KEY_HEX` | `common/credentials/ea/crysis2.datapatch_key_hex` |
| `UNISPY_CRYSIS2_DATAPATCH_SALT_HEX` | `common/credentials/ea/crysis2.datapatch_salt_hex` |
| `UNISPY_CRYSIS2_MAX_UPLOAD_BYTES` | `CONFIG.electronic_arts.crysis_2.max_upload_bytes` |
| `UNISPY_DLS1_ENVIRONMENT` | `CONFIG.nintendo_wifi_connection.dls1.environment` |
| `UNISPY_DLS1_INTERNAL_TOKEN` | `CONFIG.nintendo_wifi_connection.dls1.internal_token` |
| `UNISPY_DLS1_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.dls1.max_requests_per_sec_per_ip` |
| `UNISPY_DLS1_PUBLIC_URL` | `CONFIG.nintendo_wifi_connection.dls1.public_url` |
| `UNISPY_DLS1_REQUIRE_TITLE_POLICY` | `CONFIG.nintendo_wifi_connection.dls1.require_title_policy` |
| `UNISPY_DME_ADDRESS` | `CONFIG.sony_computer_entertainment.dme.address` |
| `UNISPY_DME_NAT_ADDRESS` | `CONFIG.sony_computer_entertainment.dme.nat_address` |
| `UNISPY_DME_NAT_PORT` | `CONFIG.sony_computer_entertainment.dme.nat_port` |
| `UNISPY_DME_PORT` | `CONFIG.sony_computer_entertainment.dme.port` |
| `UNISPY_DME_SERVER_VERSION` | `CONFIG.sony_computer_entertainment.dme.server_version` |
| `UNISPY_DME_UDP_ADDRESS` | `CONFIG.sony_computer_entertainment.dme.udp_address` |
| `UNISPY_DME_UDP_PORT` | `CONFIG.sony_computer_entertainment.dme.udp_port` |
| `UNISPY_DWC_GAMESTATS2_ADMIN_ALLOWED_IPS` | `CONFIG.nintendo_wifi_connection.game_stats_2.admin_allowed_ips` |
| `UNISPY_DWC_GAMESTATS2_CHALLENGE_TTL_SECS` | `CONFIG.nintendo_wifi_connection.game_stats_2.challenge_ttl_secs` |
| `UNISPY_DWC_GAMESTATS2_ENVIRONMENT` | `CONFIG.nintendo_wifi_connection.game_stats_2.environment` |
| `UNISPY_DWC_GAMESTATS2_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.game_stats_2.max_requests_per_sec_per_ip` |
| `UNISPY_DWC_GAMESTATS2_TITLES` | `CONFIG.nintendo_wifi_connection.game_stats_2.titles` |
| `UNISPY_FESL_ACTIVITY_TIMEOUT_SECS` | `CONFIG.electronic_arts.fesl.activity_timeout_secs` |
| `UNISPY_FESL_ALLOW_LEGACY` | `CONFIG.electronic_arts.fesl.allow_legacy` |
| `UNISPY_FESL_CLIENT_SUBDOMAIN` | `CONFIG.electronic_arts.fesl.client_subdomain` |
| `UNISPY_FESL_DOMAIN` | `CONFIG.electronic_arts.fesl.domain` |
| `UNISPY_FESL_GAMESPY_NAMESPACEID` | `CONFIG.electronic_arts.fesl.gamespy_namespaceid` |
| `UNISPY_FESL_GAMESPY_PARTNERID` | `CONFIG.electronic_arts.fesl.gamespy_partnerid` |
| `UNISPY_FESL_LOGIN_CRYPTO_PRIVATE_KEY_FILE` | `CONFIG.electronic_arts.fesl.login_crypto_private_key_file` |
| `UNISPY_FESL_MESSENGER_HOST` | `CONFIG.electronic_arts.fesl.messenger_host` |
| `UNISPY_FESL_MESSENGER_PORT` | `CONFIG.electronic_arts.fesl.messenger_port` |
| `UNISPY_FESL_REMOTE_AUTH_ISSUER` | `CONFIG.electronic_arts.fesl.remote_auth_issuer` |
| `UNISPY_FESL_REMOTE_AUTH_TOKEN_TTL_SECS` | `CONFIG.electronic_arts.fesl.remote_auth_token_ttl_secs` |
| `UNISPY_FESL_SERVER_SUBDOMAIN` | `CONFIG.electronic_arts.fesl.server_subdomain` |
| `UNISPY_FESL_THEATER_CLIENT_PORT` | `CONFIG.electronic_arts.fesl.theater_client_port` |
| `UNISPY_FESL_THEATER_HOST` | `CONFIG.electronic_arts.fesl.theater_host` |
| `UNISPY_FESL_THEATER_SERVER_PORT` | `CONFIG.electronic_arts.fesl.theater_server_port` |
| `UNISPY_FESL_TLS` | `CONFIG.electronic_arts.fesl.tls` |
| `UNISPY_GAMESTATS_KEYS_FILE` | `common/credentials/gamespy/gamestats.keys_file` |
| `UNISPY_MAS_AUTO_CREATE_ACCOUNTS` | `CONFIG.sony_computer_entertainment.medius_authentication_server.auto_create_accounts` |
| `UNISPY_MAS_MLS_ADDRESS` | `CONFIG.sony_computer_entertainment.medius_authentication_server.mls_address` |
| `UNISPY_MAS_MLS_PORT` | `CONFIG.sony_computer_entertainment.medius_authentication_server.mls_port` |
| `UNISPY_MAS_NAT_ADDRESS` | `CONFIG.sony_computer_entertainment.medius_authentication_server.nat_address` |
| `UNISPY_MAS_NAT_PORT` | `CONFIG.sony_computer_entertainment.medius_authentication_server.nat_port` |
| `UNISPY_MAS_PS3_HELLO_FILE` | `CONFIG.sony_computer_entertainment.medius_authentication_server.ps3_hello_file` |
| `UNISPY_MAS_SERVER_VERSION` | `CONFIG.sony_computer_entertainment.medius_authentication_server.server_version` |
| `UNISPY_MAS_SESSION_TTL_SECS` | `CONFIG.sony_computer_entertainment.medius_authentication_server.session_ttl_secs` |
| `UNISPY_MAS_USERS` | `common/credentials/sce/mas.users` |
| `UNISPY_MAS_USERS_FILE` | `common/credentials/sce/mas.users_file` |
| `UNISPY_MEDIUS_RSA_D` | `CONFIG.sony_computer_entertainment.medius.rsa_d` |
| `UNISPY_MEDIUS_RSA_N` | `CONFIG.sony_computer_entertainment.medius.rsa_n` |
| `UNISPY_MKW_RACE_DOWNLOAD_GAME_ID` | `CONFIG.nintendo_wifi_connection.mario_kart_wii_race.download_game_id` |
| `UNISPY_MKW_RACE_INTERNAL_TOKEN` | `CONFIG.nintendo_wifi_connection.mario_kart_wii_race.internal_token` |
| `UNISPY_MKW_RACE_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.mario_kart_wii_race.max_requests_per_sec_per_ip` |
| `UNISPY_MLS_ADDRESS` | `CONFIG.sony_computer_entertainment.medius_lobby_server.address` |
| `UNISPY_MLS_CHANNELS` | `CONFIG.sony_computer_entertainment.medius_lobby_server.channels` |
| `UNISPY_MLS_DME_ADDRESS` | `CONFIG.sony_computer_entertainment.medius_lobby_server.dme_address` |
| `UNISPY_MLS_DME_PORT` | `CONFIG.sony_computer_entertainment.medius_lobby_server.dme_port` |
| `UNISPY_MLS_LOCATION_NAME` | `CONFIG.sony_computer_entertainment.medius_lobby_server.location_name` |
| `UNISPY_MLS_NAT_ADDRESS` | `CONFIG.sony_computer_entertainment.medius_lobby_server.nat_address` |
| `UNISPY_MLS_NAT_PORT` | `CONFIG.sony_computer_entertainment.medius_lobby_server.nat_port` |
| `UNISPY_MLS_POLICY_FILE` | `CONFIG.sony_computer_entertainment.medius_lobby_server.policy_file` |
| `UNISPY_MLS_PORT` | `CONFIG.sony_computer_entertainment.medius_lobby_server.port` |
| `UNISPY_MLS_SERVER_VERSION` | `CONFIG.sony_computer_entertainment.medius_lobby_server.server_version` |
| `UNISPY_MUIS_HTTP_TOKEN` | `CONFIG.sony_computer_entertainment.medius_universe_information_server.http_token` |
| `UNISPY_MUIS_MAX_USERS` | `CONFIG.sony_computer_entertainment.medius_universe_information_server.max_users` |
| `UNISPY_MUIS_MUM_ADDRESS` | `CONFIG.sony_computer_entertainment.medius_universe_information_server.mum_address` |
| `UNISPY_MUIS_MUM_PORT` | `CONFIG.sony_computer_entertainment.medius_universe_information_server.mum_port` |
| `UNISPY_MUIS_SVO_URL` | `CONFIG.sony_computer_entertainment.medius_universe_information_server.svo_url` |
| `UNISPY_NAS_DLS1_HOST` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.dls1_host` |
| `UNISPY_NAS_LOGIN_RETENTION_SECS` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.login_retention_secs` |
| `UNISPY_NAS_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.max_requests_per_sec_per_ip` |
| `UNISPY_NAS_NODE_HEADER` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.node_header` |
| `UNISPY_NAS_PROFANITY_FILE` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.profanity_file` |
| `UNISPY_NAS_PROFANITY_TERMS` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.profanity_terms` |
| `UNISPY_NAS_REMOTE_AUTH_ISSUER` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.remote_auth_issuer` |
| `UNISPY_NAS_REMOTE_AUTH_TOKEN_TTL_SECS` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.remote_auth_token_ttl_secs` |
| `UNISPY_NAS_REQUIRE_PASSWORD` | `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.require_password` |
| `UNISPY_NATNEG_MODE` | `CONFIG.gamespy.nat_negotiation.mode` |
| `UNISPY_NATNEG_PUBLIC_IP` | `CONFIG.gamespy.nat_negotiation.public_ip` |
| `UNISPY_NP_SEED_SERVERS` | `CONFIG.sony_computer_entertainment.np.seed_servers` |
| `UNISPY_NWMASTER_ACCOUNTS` | `common/credentials/bioware/nwmaster.accounts` |
| `UNISPY_NWMASTER_AVAILABILITY_TTL_SECS` | `CONFIG.bioware.neverwinter_nights_master.availability_ttl_secs` |
| `UNISPY_NWMASTER_CREATION_KEY_FILE` | `CONFIG.bioware.neverwinter_nights_master.creation_key_file` |
| `UNISPY_NWMASTER_GAME_VERSION` | `CONFIG.bioware.neverwinter_nights_master.game_version` |
| `UNISPY_NWMASTER_MAX_AVAILABILITIES` | `CONFIG.bioware.neverwinter_nights_master.max_availabilities` |
| `UNISPY_NWMASTER_MAX_PRESENCE` | `CONFIG.bioware.neverwinter_nights_master.max_presence` |
| `UNISPY_NWMASTER_MAX_SERVERS` | `CONFIG.bioware.neverwinter_nights_master.max_servers` |
| `UNISPY_NWMASTER_MOTD` | `CONFIG.bioware.neverwinter_nights_master.motd` |
| `UNISPY_NWMASTER_SERVER_TTL_SECS` | `CONFIG.bioware.neverwinter_nights_master.server_ttl_secs` |
| `UNISPY_NWMASTER_UNREGISTERED_PRESENCE_TTL_SECS` | `CONFIG.bioware.neverwinter_nights_master.unregistered_presence_ttl_secs` |
| `UNISPY_PARTNER_AUTH_RESOLVER_ISSUER` | `common/credentials/gamespy/partner_auth.resolver_issuer` |
| `UNISPY_PARTNER_AUTH_RESOLVER_REQUEST_KEY_ID` | `common/credentials/gamespy/partner_auth.resolver_request_key_id` |
| `UNISPY_PARTNER_AUTH_RESOLVER_REQUEST_PRIVATE_KEY` | `common/credentials/gamespy/partner_auth.resolver_request_private_key` |
| `UNISPY_PARTNER_AUTH_RESOLVER_RESPONSE_KEY_ID` | `common/credentials/gamespy/partner_auth.resolver_response_key_id` |
| `UNISPY_PARTNER_AUTH_RESOLVER_RESPONSE_PRIVATE_KEY` | `common/credentials/gamespy/partner_auth.resolver_response_private_key` |
| `UNISPY_PARTNER_AUTH_SOURCE_IP` | `CONFIG.gamespy.partner_auth.source_ip` |
| `UNISPY_PARTNER_AUTH_SOURCE_PORT` | `CONFIG.gamespy.partner_auth.source_port` |
| `UNISPY_PKMN_GAMESYNC_ALLOW_OVERWRITE_UPLOADED_SAVE` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.allow_overwrite_uploaded_save` |
| `UNISPY_PKMN_GAMESYNC_ALLOW_PLAYER_VERSION_MISMATCH` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.allow_player_version_mismatch` |
| `UNISPY_PKMN_GAMESYNC_BASIC_AUTH_HEADER` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.basic_auth_header` |
| `UNISPY_PKMN_GAMESYNC_CLEAR_DOWNLOAD_PAYLOAD_ON_WAKE` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.clear_download_payload_on_wake` |
| `UNISPY_PKMN_GAMESYNC_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GAMESYNC_SLEEPY_BITLIST_HEX` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.sleepy_bitlist_hex` |
| `UNISPY_PKMN_GAMESYNC_WORLDBATTLE_MODE` | `CONFIG.nintendo_wifi_connection.pokemon_game_sync.worldbattle_mode` |
| `UNISPY_PKMN_GLOBAL_TERMINAL_GEN4_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.pokemon_global_terminal_gen4.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GLOBAL_TERMINAL_GEN5_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.pokemon_global_terminal_gen5.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GTS_FLED_AFTER_SECS` | `CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.fled_after_secs` |
| `UNISPY_PKMN_GTS_GEN4_KEY` | `common/credentials/dwc/pkmn_gts.gen4_key` |
| `UNISPY_PKMN_GTS_GEN5_KEY` | `common/credentials/dwc/pkmn_gts.gen5_key` |
| `UNISPY_PKMN_GTS_INFO_MODE` | `CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.info_mode` |
| `UNISPY_PKMN_GTS_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GTS_RESULT_MODE` | `CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.result_mode` |
| `UNISPY_PKMN_GTS_WRAPPER_TOKEN_TTL_SECS` | `CONFIG.nintendo_wifi_connection.pokemon_global_trade_station.wrapper_token_ttl_secs` |
| `UNISPY_PKMN_PLAZA_INTERNAL_TOKEN` | `CONFIG.nintendo_wifi_connection.pokemon_plaza.internal_token` |
| `UNISPY_PKMN_PLAZA_KEY` | `CONFIG.nintendo_wifi_connection.pokemon_plaza.key` |
| `UNISPY_PKMN_PLAZA_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.pokemon_plaza.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_PLAZA_WRAPPER_TOKEN_TTL_SECS` | `CONFIG.nintendo_wifi_connection.pokemon_plaza.wrapper_token_ttl_secs` |
| `UNISPY_PKMN_VLDT_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.pokemon_validation.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_VLDT_RESPONSE_TAIL_HEX` | `CONFIG.nintendo_wifi_connection.pokemon_validation.response_tail_hex` |
| `UNISPY_PKMN_VLDT_SIGNATURE_HEX` | `CONFIG.nintendo_wifi_connection.pokemon_validation.signature_hex` |
| `UNISPY_PUBLIC_API_SERVICE_TOKEN` | `common/credentials/common/public_api.service_token` |
| `UNISPY_RELAY_API_URL` | `CONFIG.common.relay.api_url` |
| `UNISPY_RELAY_CONFIG` | `CONFIG.common.relay.config` |
| `UNISPY_RELAY_NAT_HOST` | `CONFIG.common.relay.nat_host` |
| `UNISPY_RELAY_QR_HOST` | `CONFIG.common.relay.qr_host` |
| `UNISPY_REMOTE_AUTH_TOKEN_TTL_SECS` | `CONFIG.nintendo_wifi_connection.remote_auth.token_ttl_secs` |
| `UNISPY_SAKE_FILE_MAX_UPLOAD_BYTES` | `CONFIG.gamespy.sake.file_max_upload_bytes` |
| `UNISPY_SAKE_FILE_OWNER_QUOTA_BYTES` | `CONFIG.gamespy.sake.file_owner_quota_bytes` |
| `UNISPY_SAKE_FILE_REQUIRE_SESSION` | `CONFIG.gamespy.sake.file_require_session` |
| `UNISPY_SCE_DNAS_ADMIN_TOKEN` | `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.admin_token` |
| `UNISPY_SCE_DNAS_MASTER_SEED_FILE` | `common/credentials/sce/sce_dnas.master_seed_file` |
| `UNISPY_SCE_DNAS_MATERIAL_FILE` | `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.material_file` |
| `UNISPY_SCE_DNAS_SIG_TOKEN_PREFIX` | `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.sig_token_prefix` |
| `UNISPY_WEBSERVICES_TLS` | `CONFIG.gamespy.webservices.tls` |
| `UNISPY_WIICONNECT24_HASH_KEY` | `CONFIG.nintendo_wifi_connection.wii_connect_24.hash_key` |
| `UNISPY_WIICONNECT24_INTERNAL_TOKEN` | `CONFIG.nintendo_wifi_connection.wii_connect_24.internal_token` |
| `UNISPY_WIICONNECT24_MAIL_INTERVAL_MINUTES` | `CONFIG.nintendo_wifi_connection.wii_connect_24.mail_interval_minutes` |
| `UNISPY_WIICONNECT24_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.nintendo_wifi_connection.wii_connect_24.max_requests_per_sec_per_ip` |

## Protocol recorder

To diagnose a game session, edit the existing [frontend.json](../common/config/frontend.json)
on the player's machine. Keep the backend section and add or update this field,
then restart the frontend.

```json
{
  "protocol_recorder": {
    "enabled": true,
    "services": ["PresenceConnectionManager", "PresenceSearchPlayer"],
    "directory": "~/.unispy/traces",
    "max_bytes": 10485760,
    "backups": 3
  }
}
```

Recording defaults to off. An empty service list selects all instrumented
listeners. Use exact server names. Reproduce the issue, set enabled to false
and restart. In a container, mount a writable private directory at the configured
path to retain output. The recorder writes protocol-PID.jsonl on demand, with
three rotated files per process by default. Delete old process files when done.

Read one JSON object per application frame or separate send. Group by
connection_id and sort by UTC time to follow a session. Each request_id
identifies a local trace, including nested commands. Event ms values are offsets
from the start of that trace. For a failed login, look for LoginHandler, the
backend HTTP status, exception type, stack locations and the sent err field.
A backend status of 450 indicates a protocol exception. Check whether the game
received the expected protocol error code. A sent event confirms a successful
local write, not receipt by the game.

PCM and PSP show ordered recognized fields, numeric diagnostics and the final
marker. Other values are masked. Opaque binary, encrypted data and HTTP bodies
are summarized by size. Model field names and selected numeric values are
recorded without raw JSON, credentials, headers, exception messages or stack
locals. Review traces before sharing. They are diagnostic summaries and cannot
replay login packets. Traces are capped at 64 events and the configured file
size. A truncated flag indicates omitted events.

Coverage follows the shared ClientBase dispatch, command and send paths.
Decoding before dispatch, direct socket writes, QUIC tunnel traffic, DNS and
TLS handshakes may bypass these hooks. Use transport logs for those cases.

## UniSpyNet game authenticator

On the backend only, create common/credentials/common/game_auth.json with restricted read permissions. Replace the key with the UniSpyNet UNISPY_GAME_AUTH_KEY and use approved game IDs from UniSpyNet.

```json
{
  "origin": "https://accounts.example.org",
  "key": "<shared random secret of at least 32 characters>",
  "games": {
    "gamespy:bf2": "<GameSpy game UUID>",
    "ea:fesl": "<EA game UUID>"
  }
}
```

GameSpy uses the lower-case game name. FESL uses one shared mapping. Enable only the entries you need. For a new GameSpy account use the registered email or username@unispy.invalid and enter the current six digits as password. FESL creates the account and persona on first successful login. Each successful registration or sign-in consumes one code. Games that automatically sign in with the registration password will need a manual retry with the next code.

Existing password accounts retain their old credentials. Linked accounts require UniSpyNet even when the mapping is removed. Unmapped games retain legacy registration, so do not enter codes in them. Never distribute the backend key to players.

## Desktop listener selection

From src, run `python -m frontends.desktop direct electronic_arts gamespy` to start only those groups. Run `python -m frontends.desktop dns electronic_arts gamespy` separately for matching DNS overrides. Supply one or more groups from common/dns/dns.json. Unselected domains go upstream. No system DNS settings or config files are modified. The standalone server commands keep their original defaults. Use the normal backend and configured ports, including the required permission for privileged ports.
