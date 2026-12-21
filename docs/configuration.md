# UniSpy configuration

Run `python3 docker/configure.py` from a fresh checkout. Offline packages use `python3 configure.py`. For existing deployments, back up the old files, stop the services and add `--upgrade` before recreating containers. Keep the database password in sync with `docker/compose/.env`.

The installer preserves signing keys and database credentials. Previous JSON documents with options are archived under `common/legacy-settings/` before cleanup. This archive can contain secrets. Review custom settings against the source defaults before restarting, particularly GameSpy operator IDs, TLS endpoints and relay limits. Archived options are never loaded at startup.

## Runtime files

* `common/config/backend.json` holds PostgreSQL settings, the public IP check and game authentication policy.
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
| gamespy.json | Core GameSpy, PT, Arcade, BFMC, AccountWeb, Brigades, Direct2Game |
| relay.json | UniSpy Relay Server (URS) and QUICRelay |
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

## Game authentication

Set the top-level `authentication` field in `common/config/backend.json` and restart the backend. Preserve PostgreSQL and other existing settings. The selection is deployment-wide for GameSpy GP and EA FESL password logins. Frontend listener settings and partner tokens remain separate.

### Local (default)

```json
{
  "authentication": { "mode": "local" }
}
```

Omitting the field has the same effect. Use the existing game credentials. No UniSpyNet key, endpoint, portal or network connection is needed. A previously linked account cannot use its binding as a password.

### UniSpyNet

```json
{
  "authentication": {
    "mode": "unispynet",
    "origin": "https://accounts.example.org",
    "timeout": 5
  }
}
```

Replace the example origin with your UniSpyNet origin. HTTP is allowed only on loopback for development. The timeout is in seconds. Install the value of UniSpyNet's `UNISPY_GAME_AUTH_KEY` in the backend-only file `common/credentials/common/unispynet.key` (mode 0600, at least 32 printable ASCII characters). Generate a random key with `openssl rand -hex 32`. Do not send it to the frontend or players. A missing key, invalid mode or invalid origin prevents startup.

Upgrade both applications together. The backend calls `POST /api/v1/auth/game` without a game ID. Move the key and origin from the old game_auth.json to the locations above and explicitly enable unispynet before restarting. The old file is ignored. No game mapping or catalog approval is needed. The backend stores game profiles locally. UniSpyNet verifies previous service account bindings against the user and protocol. Existing local and remote accounts remain separate. Switching modes does not convert credentials or link accounts by email.

Use the registered email or username@unispy.invalid for GameSpy registration. EA FESL provisions a persona on first successful login. Enter the six-digit code as the game password. Each successful verification consumes one code. Wait for the next code after registration. Failed remote verification never falls back to local passwords. Legacy password-only operations such as direct chat and Web password lookup reject local credentials in this mode. They do not consume another code. Other game protocols retain their own authentication.

For GameSpy challenge-only login in UniSpyNet mode, provision the current
six-digit code on the player device in the `unispynet` section of
`common/credentials/player/protocols.json`, keyed by the exact GameSpy login
identifier. Use a string to preserve leading zeroes. Refresh it after use
or expiry. The device checks the game response locally before sending the
code to the existing platform verification endpoint. Never commit this file.
Standalone login continues to use the local player credentials.

## Authenticated frontend transport

Keep both ends in `local` mode for a standalone deployment. Missing mode fields default to local. HTTP and WS use the configured address with no account or token exchange. Only use local mode on a trusted network.

For the authenticated desktop deployment:

1. Deploy UniSpyNet with the frontend token endpoint. Set `authentication.mode` to `unispynet` in backend.json as above. The origin must exactly match UniSpyNet PUBLIC_ORIGIN. The backend fetches RS256 signing keys from that origin's `/.well-known/jwks.json` and caches them for up to five minutes.
2. Install the PEM chain (leaf first) in `common/credentials/common/backend.crt` and the matching private key in `common/credentials/common/backend.key`. Restrict key access to the backend process. Include the advertised hostname in the certificate SAN. Start the backend with `python -m backends.server` from src or use the updated backend Compose service. The default port stays 8080. The health probes do not require JWTs. Keep the health endpoints private.
3. In the trusted desktop installation, set the backend object in `common/config/frontend.json` as shown below. Keep other fields. Supply only a public CA certificate for private PKI. A relative path resolves under common/config. Omit ca_file for normal public roots. Certificate and hostname checks are mandatory. Do not distribute the backend's private credentials.
4. Configure the Python executable and trusted server checkout in UniSpyClient. Sign into the same UniSpyNet issuer, select service groups and start Direct. Use distinct configured listener server IDs on different machines. A duplicate online ID returns HTTP 409. Standalone DNS and the QUIC player do not launch authenticated Direct listeners.

```json
{
  "backend": {
    "mode": "unispynet",
    "url": "backend.example.org:8080",
    "ca_file": "backend-ca.pem"
  }
}
```

Update UniSpyNet with migration 007_frontends.sql and upgrade UniSpyClient before starting authenticated services. Tokens missing frontend_id are rejected. The client registers once per issuer and account, saves the returned frontend_id and reuses it on subsequent launches. Disabling or removing a device blocks renewal. Offline grants remain usable until expiry. The client creates one launch UUID and requests a 15-minute grant. Each line on the private stdin pipe contains the same instance_id and a new access_token. Account and refresh credentials stay in UniSpyClient. The desktop client schedules renewal 90 seconds before expiry and closes the pipe on failure or logout. The frontend unregisters on EOF. Do not provide tokens in shell arguments, configuration, query strings or logs.

Each HTTPS request and WSS handshake requires a frontend bearer grant. When a protocol already uses Authorization, the frontend grant uses X-UniSpy-Frontend. The backend checks issuer, audience `unispy-backend`, scopes `frontend:register frontend:access`, instance and session-bound lease ownership. WebSockets reconnect after rotation, expire with the grant and recheck leases every 30 seconds. Offline JWT validation can continue to accept a revoked session until token expiry. Game account verification additionally requires the same UniSpyNet user as the token subject. Legacy game TLS and GameSpy Web Auth certificates are independent.

## Upgrading the protocol adapters

Deploy the frontend and backend from the same revision. The internal request
and response fields changed. Drain active game sessions first and let pending
Nintendo challenges expire. Existing database password formats are unchanged.

* For a password-protected account or resource, the device creates a random
  grant and encrypts a copy using a fresh salt, PBKDF2-SHA256 and AES-GCM.
  The backend stores the grant and the encrypted copy. On login the device
  requests only the encrypted copy and unlocks it locally. The backend checks
  ownership of the grant in the final transaction. Keep grants private.
  This applies to local logins. Existing UniSpyNet redemption stays separate.
* Initialize a fresh database with the matching schemas. Previous password
  records cannot be used directly. Recreate local accounts or prepare them
  again from their original inputs. Keep the original database backed up.
* Pending Nintendo game proofs, DNAS echo mappings and local partner
  challenges live in frontend memory. Use the same running frontend for the
  exchange. Restart the handshake after a restart or cache eviction.
* GameSpy Chat, Server Browser V2, Game Status and SAKE use the bundled
  catalog in `src/frontends/gamespy/library/title_keys.py`. Add custom game
  IDs and names there before deploying. An entry in the database alone
  cannot supply a frontend compatibility key.
* Configure Nintendo GameStats2 titles on the frontend as described in
  [the ranking guide](dwc/gamestats2.md). Configure the existing Pokémon
  GTS and Plaza compatibility keys there as well.
* DNAS signing and sealed title registration require the existing DNAS
  material and seed on an operator-controlled frontend. ChatClub uses the
  existing room key on that frontend. Do not copy operator credentials to
  player installations or commit them. The backend retains administration
  checks, title metadata, sealed blobs, ownership and session records.
* The WAPP and WiiConnect24 listeners generate ETags and answer conditional
  requests. Crysis 2 listeners supply logical file IDs. Direct internal API
  clients must send the new fields or use the corresponding frontend.

## Trusted offline Frontend

Run the game listeners on the player's device. Only trusted frontends should
reach the offline backend. Keep its internal APIs off public networks. The
backend enforces account status, product eligibility, lease ownership, profile
bindings and database transactions. The backend image contains no frontend code.

The frontend reads `common/credentials/player/protocols.json` relative to the
deployment root. The file is optional for protocols that do not need local
credentials. Keep it private and exclude it from release images. Use a JSON
object with one nested string map per service.

| Map | Lookup key | Local value |
| --- | --- | --- |
| `gpcm` | SDK login name or nick and email joined by @ | GameSpy password MD5 hex |
| `partner` | Partner token | Matching challenge |
| `nwn` | Account name | NWN password MD5 hex |
| `cdkey` | Lowercase MD5 of the exact product key | Local product key |
| `web_cdkey` | Decimal profile ID | Local Web Auth product key |
| `gamestats` | Decimal profile ID | Player statistics proof secret |

Successful local registration and NAS partner handoff can populate the running
frontend's memory. Separate processes do not share this cache. After restart,
existing accounts need local credentials or a new handoff. Missing proof inputs
cannot authorize a login or score. Use credentials supplied locally by their
owner. Do not distribute database credentials. For Web Auth, configure the
verification public key on the frontend. Retain the original WiiConnect24
hash key on the player frontend for compatibility with existing accounts.

### Offline conversion on the player device

From the source root, run the commands below with restricted file permissions.
Pass only prepared outputs to the corresponding import step.

```sh
umask 077
export PYTHONPATH=src
python -m frontends.verification.prepare fesl < accounts.json > accounts.prepared.json
python -m frontends.verification.prepare medius < users.txt > users.prepared.txt
python -m frontends.verification.prepare nwn < nwn.txt > nwn.prepared.txt
python -m frontends.verification.prepare gamestats < players.json > players.prepared.json
python -m frontends.verification.prepare atlas --connection "$CONNECTION_UUID" < report.bin > report.scj1
python -m frontends.verification.prepare md5 < asset.bin > asset.md5
```

The FESL input is a JSON array with a password per account. The result replaces
each password with a grant and encrypted copy. Medius and NWMaster accept
one `name:password` per line. Supply comma-separated prepared NWMaster entries
to the ACCOUNTS setting. For GameStats, supply a JSON object keyed by profile
ID with the original statistics secret as its value. Only the prepared JSON
goes to the backend.
Point `mas.users_file` at the prepared file or use its comma-separated entries in
`mas.users`. Use fresh records for the new storage format.

Prepare legacy ATLAS reports on the frontend using the original binary report
and connection ID. The converter emits a JSON object. Store its `snapshot`
array in the JSONB column and its `report_digest` string in the text column
of the same connection in one transaction. Keep a backup of the original
data. The current schema requires both fields for submitted reports.

Supply the frontend
MD5 value in `gamespy.gcd_keys.key_hash` or `gamespy.arcade_service_files.md5`
for new entries. Hash the exact bytes without a trailing newline for product keys.
