# UniSpy configuration

Run `python3 docker/configure.py` from a fresh checkout with OpenSSL installed. Offline packages use `python3 configure.py`. For existing deployments, back up the old files, stop the services and add `--upgrade` before recreating containers. Keep the database password in sync with `docker/compose/.env`.

The installer preserves signing keys and database credentials. Previous JSON documents with options are archived under `common/legacy-settings/` before cleanup. This archive can contain secrets. Review custom settings against the source defaults before restarting, particularly GameSpy operator IDs, TLS endpoints and relay limits. Archived options are never loaded at startup.

## Runtime files

* `common/config/backend.json` holds PostgreSQL settings and the public IP check.
* `frontend.json` holds the backend endpoint. `gamespy.json` contains listeners.
* `logging.json` and `unittest.json` contain logging and test behavior.
* Protocol defaults live in `src/core/module_settings.py`. The names below refer to Python fields such as `CONFIG.gamespy.chat.operator_ids`. Change the corresponding model default and rebuild. Container launch values live in `src/core/deployments.py` and take precedence. JSON options are rejected.
* `src/core/credentials.py` lists the credential files. Write each value directly to its file with mode 0600. Keep credentials outside version control. The backend shares PCM signing keys with GameSpy PCM and the URS token with NATNEG. Keep port 8080 restricted to trusted frontends.
* The CI runner injects disposable fixtures for isolated tests. Production services never load those fixtures.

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
| `UNISPY_ACCOUNT_WEB_BIND` | `CONFIG.gamespy.account_web.bind` |
| `UNISPY_ACCOUNT_WEB_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.gamespy.account_web.max_requests_per_sec_per_ip` |
| `UNISPY_ACCOUNT_WEB_REMINDER_COOLDOWN_SECS` | `CONFIG.gamespy.account_web.reminder_cooldown_secs` |
| `UNISPY_ARCADE_BIND` | `CONFIG.gamespy.arcade.bind` |
| `UNISPY_ARCADE_RA3_RATINGS` | `CONFIG.gamespy.arcade.ra3_ratings` |
| `UNISPY_ARCADE_ROOM_KEY` | `common/credentials/gamespy/arcade.room_key` |
| `UNISPY_AUTH_KEY` | `CONFIG.gamespy.auth.key` |
| `UNISPY_AUTH_PUBLIC_KEY` | `CONFIG.gamespy.auth.public_key` |
| `UNISPY_BFMC_BIND` | `CONFIG.gamespy.bfmc.bind` |
| `UNISPY_BFMC_GAMENAME` | `CONFIG.gamespy.bfmc.gamename` |
| `UNISPY_BFMC_NAMESPACE_ID` | `CONFIG.gamespy.bfmc.namespace_id` |
| `UNISPY_BFMC_NOTIFICATIONS` | `CONFIG.gamespy.bfmc.notifications` |
| `UNISPY_BLAZE_REDIRECTOR_ALLOW_LEGACY` | `CONFIG.ea.blaze_redirector.allow_legacy` |
| `UNISPY_BLAZE_REDIRECTOR_BIND` | `CONFIG.ea.blaze_redirector.bind` |
| `UNISPY_BLAZE_REDIRECTOR_MAX_FRAME_BYTES` | `CONFIG.ea.blaze_redirector.max_frame_bytes` |
| `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_HOST` | `CONFIG.ea.blaze_redirector.server_instance_host` |
| `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_PORT` | `CONFIG.ea.blaze_redirector.server_instance_port` |
| `UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_SECURE` | `CONFIG.ea.blaze_redirector.server_instance_secure` |
| `UNISPY_BRIGADES_BIND` | `CONFIG.gamespy.brigades.bind` |
| `UNISPY_BRIGADES_INTERNAL_TOKEN` | `CONFIG.gamespy.brigades.internal_token` |
| `UNISPY_CNC_MANGLER_BIND` | `CONFIG.ea.cnc_mangler.bind` |
| `UNISPY_CNC_MATCHBOT_CDKEY` | `common/credentials/ea_matchbot/cnc_matchbot.cdkey` |
| `UNISPY_CNC_MATCHBOT_GAME` | `CONFIG.ea.cnc_matchbot.game` |
| `UNISPY_CNC_MATCHBOT_GROUPID` | `CONFIG.ea.cnc_matchbot.groupid` |
| `UNISPY_CNC_MATCHBOT_NICK` | `CONFIG.ea.cnc_matchbot.nick` |
| `UNISPY_CNC_MATCHBOT_PEERCHAT` | `CONFIG.ea.cnc_matchbot.peerchat` |
| `UNISPY_CNC_MATCHBOT_PROFILEID` | `CONFIG.ea.cnc_matchbot.profileid` |
| `UNISPY_CNC_MATCHBOT_SECRET_KEY` | `common/credentials/ea_matchbot/cnc_matchbot.secret_key` |
| `UNISPY_CNC_ONLINE_BIND` | `CONFIG.ea.cnc_online.bind` |
| `UNISPY_CNC_ONLINE_LADDER_BIND` | `CONFIG.ea.cnc_online.ladder_bind` |
| `UNISPY_CNC_ONLINE_LADDER_GAME` | `CONFIG.ea.cnc_online.ladder_game` |
| `UNISPY_CRYSIS2_ANTICHEAT_KEY_HEX` | `common/credentials/ea/crysis2.anticheat_key_hex` |
| `UNISPY_CRYSIS2_ANTICHEAT_SALT_HEX` | `common/credentials/ea/crysis2.anticheat_salt_hex` |
| `UNISPY_CRYSIS2_BIND` | `CONFIG.ea.crysis2.bind` |
| `UNISPY_CRYSIS2_DATAPATCH_CVARS` | `CONFIG.ea.crysis2.datapatch_cvars` |
| `UNISPY_CRYSIS2_DATAPATCH_KEY_HEX` | `common/credentials/ea/crysis2.datapatch_key_hex` |
| `UNISPY_CRYSIS2_DATAPATCH_SALT_HEX` | `common/credentials/ea/crysis2.datapatch_salt_hex` |
| `UNISPY_CRYSIS2_MAX_UPLOAD_BYTES` | `CONFIG.ea.crysis2.max_upload_bytes` |
| `UNISPY_DIRECT2GAME_BIND` | `CONFIG.gamespy.direct2game.bind` |
| `UNISPY_DLS1_BIND` | `CONFIG.dwc.dls1.bind` |
| `UNISPY_DLS1_ENVIRONMENT` | `CONFIG.dwc.dls1.environment` |
| `UNISPY_DLS1_INTERNAL_TOKEN` | `CONFIG.dwc.dls1.internal_token` |
| `UNISPY_DLS1_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.dls1.max_requests_per_sec_per_ip` |
| `UNISPY_DLS1_PUBLIC_URL` | `CONFIG.dwc.dls1.public_url` |
| `UNISPY_DLS1_REQUIRE_TITLE_POLICY` | `CONFIG.dwc.dls1.require_title_policy` |
| `UNISPY_DME_ADDRESS` | `CONFIG.sce.dme.address` |
| `UNISPY_DME_BIND` | `CONFIG.sce.dme.bind` |
| `UNISPY_DME_NAT_ADDRESS` | `CONFIG.sce.dme.nat_address` |
| `UNISPY_DME_NAT_BIND` | `CONFIG.sce.dme.nat_bind` |
| `UNISPY_DME_NAT_PORT` | `CONFIG.sce.dme.nat_port` |
| `UNISPY_DME_PORT` | `CONFIG.sce.dme.port` |
| `UNISPY_DME_SERVER_VERSION` | `CONFIG.sce.dme.server_version` |
| `UNISPY_DME_UDP_ADDRESS` | `CONFIG.sce.dme.udp_address` |
| `UNISPY_DME_UDP_BIND` | `CONFIG.sce.dme.udp_bind` |
| `UNISPY_DME_UDP_PORT` | `CONFIG.sce.dme.udp_port` |
| `UNISPY_DWC_BIND_IP` | `CONFIG.dwc.dwc.bind_ip` |
| `UNISPY_DWC_GAMESTATS2_ADMIN_ALLOWED_IPS` | `CONFIG.dwc.dwc_gamestats2.admin_allowed_ips` |
| `UNISPY_DWC_GAMESTATS2_BIND` | `CONFIG.dwc.dwc_gamestats2.bind` |
| `UNISPY_DWC_GAMESTATS2_CHALLENGE_TTL_SECS` | `CONFIG.dwc.dwc_gamestats2.challenge_ttl_secs` |
| `UNISPY_DWC_GAMESTATS2_ENVIRONMENT` | `CONFIG.dwc.dwc_gamestats2.environment` |
| `UNISPY_DWC_GAMESTATS2_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.dwc_gamestats2.max_requests_per_sec_per_ip` |
| `UNISPY_DWC_GAMESTATS2_TITLES` | `CONFIG.dwc.dwc_gamestats2.titles` |
| `UNISPY_DWC_SERVICES` | `CONFIG.dwc.dwc.services` |
| `UNISPY_EA_SERVICES` | `CONFIG.ea.ea.services` |
| `UNISPY_FESL_ACTIVITY_TIMEOUT_SECS` | `CONFIG.ea.fesl.activity_timeout_secs` |
| `UNISPY_FESL_ALLOW_LEGACY` | `CONFIG.ea.fesl.allow_legacy` |
| `UNISPY_FESL_CLIENT_BIND` | `CONFIG.ea.fesl.client_bind` |
| `UNISPY_FESL_CLIENT_BINDS` | `CONFIG.ea.fesl.client_binds` |
| `UNISPY_FESL_CLIENT_SUBDOMAIN` | `CONFIG.ea.fesl.client_subdomain` |
| `UNISPY_FESL_DOMAIN` | `CONFIG.ea.fesl.domain` |
| `UNISPY_FESL_GAMESPY_NAMESPACEID` | `CONFIG.ea.fesl.gamespy_namespaceid` |
| `UNISPY_FESL_GAMESPY_PARTNERID` | `CONFIG.ea.fesl.gamespy_partnerid` |
| `UNISPY_FESL_LOGIN_CRYPTO_PRIVATE_KEY_FILE` | `CONFIG.ea.fesl.login_crypto_private_key_file` |
| `UNISPY_FESL_MESSENGER_HOST` | `CONFIG.ea.fesl.messenger_host` |
| `UNISPY_FESL_MESSENGER_PORT` | `CONFIG.ea.fesl.messenger_port` |
| `UNISPY_FESL_REMOTE_AUTH_ISSUER` | `CONFIG.ea.fesl.remote_auth_issuer` |
| `UNISPY_FESL_REMOTE_AUTH_TOKEN_TTL_SECS` | `CONFIG.ea.fesl.remote_auth_token_ttl_secs` |
| `UNISPY_FESL_SERVER_BIND` | `CONFIG.ea.fesl.server_bind` |
| `UNISPY_FESL_SERVER_BINDS` | `CONFIG.ea.fesl.server_binds` |
| `UNISPY_FESL_SERVER_SUBDOMAIN` | `CONFIG.ea.fesl.server_subdomain` |
| `UNISPY_FESL_THEATER_CLIENT_PORT` | `CONFIG.ea.fesl.theater_client_port` |
| `UNISPY_FESL_THEATER_HOST` | `CONFIG.ea.fesl.theater_host` |
| `UNISPY_FESL_THEATER_SERVER_PORT` | `CONFIG.ea.fesl.theater_server_port` |
| `UNISPY_FESL_TLS` | `CONFIG.ea.fesl.tls` |
| `UNISPY_GAMESTATS_KEYS_FILE` | `common/credentials/gamespy/gamestats.keys_file` |
| `UNISPY_GATEWAY_BIND_IP` | `deployments.py / gateway.bind_ip` |
| `UNISPY_MAS_AUTO_CREATE_ACCOUNTS` | `CONFIG.sce.mas.auto_create_accounts` |
| `UNISPY_MAS_BIND` | `CONFIG.sce.mas.bind` |
| `UNISPY_MAS_MLS_ADDRESS` | `CONFIG.sce.mas.mls_address` |
| `UNISPY_MAS_MLS_PORT` | `CONFIG.sce.mas.mls_port` |
| `UNISPY_MAS_NAT_ADDRESS` | `CONFIG.sce.mas.nat_address` |
| `UNISPY_MAS_NAT_PORT` | `CONFIG.sce.mas.nat_port` |
| `UNISPY_MAS_PS3_HELLO_FILE` | `CONFIG.sce.mas.ps3_hello_file` |
| `UNISPY_MAS_SERVER_VERSION` | `CONFIG.sce.mas.server_version` |
| `UNISPY_MAS_SESSION_TTL_SECS` | `CONFIG.sce.mas.session_ttl_secs` |
| `UNISPY_MAS_USERS` | `common/credentials/sce/mas.users` |
| `UNISPY_MAS_USERS_FILE` | `common/credentials/sce/mas.users_file` |
| `UNISPY_MEDIUS_RSA_D` | `CONFIG.sce.medius.rsa_d` |
| `UNISPY_MEDIUS_RSA_N` | `CONFIG.sce.medius.rsa_n` |
| `UNISPY_MKW_RACE_BIND` | `CONFIG.dwc.mkw_race.bind` |
| `UNISPY_MKW_RACE_DOWNLOAD_GAME_ID` | `CONFIG.dwc.mkw_race.download_game_id` |
| `UNISPY_MKW_RACE_INTERNAL_TOKEN` | `CONFIG.dwc.mkw_race.internal_token` |
| `UNISPY_MKW_RACE_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.mkw_race.max_requests_per_sec_per_ip` |
| `UNISPY_MLS_ADDRESS` | `CONFIG.sce.mls.address` |
| `UNISPY_MLS_BIND` | `CONFIG.sce.mls.bind` |
| `UNISPY_MLS_CHANNELS` | `CONFIG.sce.mls.channels` |
| `UNISPY_MLS_DME_ADDRESS` | `CONFIG.sce.mls.dme_address` |
| `UNISPY_MLS_DME_PORT` | `CONFIG.sce.mls.dme_port` |
| `UNISPY_MLS_LOCATION_NAME` | `CONFIG.sce.mls.location_name` |
| `UNISPY_MLS_NAT_ADDRESS` | `CONFIG.sce.mls.nat_address` |
| `UNISPY_MLS_NAT_PORT` | `CONFIG.sce.mls.nat_port` |
| `UNISPY_MLS_POLICY_FILE` | `CONFIG.sce.mls.policy_file` |
| `UNISPY_MLS_PORT` | `CONFIG.sce.mls.port` |
| `UNISPY_MLS_SERVER_VERSION` | `CONFIG.sce.mls.server_version` |
| `UNISPY_MUIS_BIND` | `CONFIG.sce.muis.bind` |
| `UNISPY_MUIS_HTTP_BIND` | `CONFIG.sce.muis.http_bind` |
| `UNISPY_MUIS_HTTP_TOKEN` | `CONFIG.sce.muis.http_token` |
| `UNISPY_MUIS_MAX_USERS` | `CONFIG.sce.muis.max_users` |
| `UNISPY_MUIS_MUM_ADDRESS` | `CONFIG.sce.muis.mum_address` |
| `UNISPY_MUIS_MUM_PORT` | `CONFIG.sce.muis.mum_port` |
| `UNISPY_MUIS_SVO_URL` | `CONFIG.sce.muis.svo_url` |
| `UNISPY_NAS_BIND` | `CONFIG.dwc.nas.bind` |
| `UNISPY_NAS_DLS1_HOST` | `CONFIG.dwc.nas.dls1_host` |
| `UNISPY_NAS_LOGIN_RETENTION_SECS` | `CONFIG.dwc.nas.login_retention_secs` |
| `UNISPY_NAS_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.nas.max_requests_per_sec_per_ip` |
| `UNISPY_NAS_NODE_HEADER` | `CONFIG.dwc.nas.node_header` |
| `UNISPY_NAS_PROFANITY_FILE` | `CONFIG.dwc.nas.profanity_file` |
| `UNISPY_NAS_PROFANITY_TERMS` | `CONFIG.dwc.nas.profanity_terms` |
| `UNISPY_NAS_REMOTE_AUTH_ISSUER` | `CONFIG.dwc.nas.remote_auth_issuer` |
| `UNISPY_NAS_REMOTE_AUTH_TOKEN_TTL_SECS` | `CONFIG.dwc.nas.remote_auth_token_ttl_secs` |
| `UNISPY_NAS_REQUIRE_PASSWORD` | `CONFIG.dwc.nas.require_password` |
| `UNISPY_NATNEG_MODE` | `CONFIG.gamespy.natneg.mode` |
| `UNISPY_NATNEG_PUBLIC_IP` | `CONFIG.gamespy.natneg.public_ip` |
| `UNISPY_NP_BIND` | `CONFIG.sce.np.bind` |
| `UNISPY_NP_SEED_SERVERS` | `CONFIG.sce.np.seed_servers` |
| `UNISPY_NP_UDP_BIND` | `CONFIG.sce.np.udp_bind` |
| `UNISPY_NWMASTER_ACCOUNTS` | `common/credentials/bioware/nwmaster.accounts` |
| `UNISPY_NWMASTER_AVAILABILITY_TTL_SECS` | `CONFIG.bioware.nwmaster.availability_ttl_secs` |
| `UNISPY_NWMASTER_BIND` | `CONFIG.bioware.nwmaster.bind` |
| `UNISPY_NWMASTER_BIND_EXTRA` | `CONFIG.bioware.nwmaster.bind_extra` |
| `UNISPY_NWMASTER_CREATION_KEY_FILE` | `CONFIG.bioware.nwmaster.creation_key_file` |
| `UNISPY_NWMASTER_GAME_VERSION` | `CONFIG.bioware.nwmaster.game_version` |
| `UNISPY_NWMASTER_MAX_AVAILABILITIES` | `CONFIG.bioware.nwmaster.max_availabilities` |
| `UNISPY_NWMASTER_MAX_PRESENCE` | `CONFIG.bioware.nwmaster.max_presence` |
| `UNISPY_NWMASTER_MAX_SERVERS` | `CONFIG.bioware.nwmaster.max_servers` |
| `UNISPY_NWMASTER_MOTD` | `CONFIG.bioware.nwmaster.motd` |
| `UNISPY_NWMASTER_SERVER_TTL_SECS` | `CONFIG.bioware.nwmaster.server_ttl_secs` |
| `UNISPY_NWMASTER_UNREGISTERED_PRESENCE_TTL_SECS` | `CONFIG.bioware.nwmaster.unregistered_presence_ttl_secs` |
| `UNISPY_PARTNER_AUTH_RESOLVER_ISSUER` | `common/credentials/gamespy/partner_auth.resolver_issuer` |
| `UNISPY_PARTNER_AUTH_RESOLVER_REQUEST_KEY_ID` | `common/credentials/gamespy/partner_auth.resolver_request_key_id` |
| `UNISPY_PARTNER_AUTH_RESOLVER_REQUEST_PRIVATE_KEY` | `common/credentials/gamespy/partner_auth.resolver_request_private_key` |
| `UNISPY_PARTNER_AUTH_RESOLVER_RESPONSE_KEY_ID` | `common/credentials/gamespy/partner_auth.resolver_response_key_id` |
| `UNISPY_PARTNER_AUTH_RESOLVER_RESPONSE_PRIVATE_KEY` | `common/credentials/gamespy/partner_auth.resolver_response_private_key` |
| `UNISPY_PARTNER_AUTH_SOURCE_IP` | `CONFIG.gamespy.partner_auth.source_ip` |
| `UNISPY_PARTNER_AUTH_SOURCE_PORT` | `CONFIG.gamespy.partner_auth.source_port` |
| `UNISPY_PKMN_GAMESYNC_ALLOW_OVERWRITE_UPLOADED_SAVE` | `CONFIG.dwc.pkmn_gamesync.allow_overwrite_uploaded_save` |
| `UNISPY_PKMN_GAMESYNC_ALLOW_PLAYER_VERSION_MISMATCH` | `CONFIG.dwc.pkmn_gamesync.allow_player_version_mismatch` |
| `UNISPY_PKMN_GAMESYNC_BASIC_AUTH_HEADER` | `CONFIG.dwc.pkmn_gamesync.basic_auth_header` |
| `UNISPY_PKMN_GAMESYNC_BIND` | `CONFIG.dwc.pkmn_gamesync.bind` |
| `UNISPY_PKMN_GAMESYNC_CLEAR_DOWNLOAD_PAYLOAD_ON_WAKE` | `CONFIG.dwc.pkmn_gamesync.clear_download_payload_on_wake` |
| `UNISPY_PKMN_GAMESYNC_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.pkmn_gamesync.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GAMESYNC_SLEEPY_BITLIST_HEX` | `CONFIG.dwc.pkmn_gamesync.sleepy_bitlist_hex` |
| `UNISPY_PKMN_GAMESYNC_WORLDBATTLE_MODE` | `CONFIG.dwc.pkmn_gamesync.worldbattle_mode` |
| `UNISPY_PKMN_GLOBAL_TERMINAL_GEN4_BIND` | `CONFIG.dwc.pkmn_global_terminal_gen4.bind` |
| `UNISPY_PKMN_GLOBAL_TERMINAL_GEN4_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.pkmn_global_terminal_gen4.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GLOBAL_TERMINAL_GEN5_BIND` | `CONFIG.dwc.pkmn_global_terminal_gen5.bind` |
| `UNISPY_PKMN_GLOBAL_TERMINAL_GEN5_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.pkmn_global_terminal_gen5.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GTS_BIND` | `CONFIG.dwc.pkmn_gts.bind` |
| `UNISPY_PKMN_GTS_FLED_AFTER_SECS` | `CONFIG.dwc.pkmn_gts.fled_after_secs` |
| `UNISPY_PKMN_GTS_GEN4_KEY` | `common/credentials/dwc/pkmn_gts.gen4_key` |
| `UNISPY_PKMN_GTS_GEN5_KEY` | `common/credentials/dwc/pkmn_gts.gen5_key` |
| `UNISPY_PKMN_GTS_INFO_MODE` | `CONFIG.dwc.pkmn_gts.info_mode` |
| `UNISPY_PKMN_GTS_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.pkmn_gts.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_GTS_RESULT_MODE` | `CONFIG.dwc.pkmn_gts.result_mode` |
| `UNISPY_PKMN_GTS_WRAPPER_TOKEN_TTL_SECS` | `CONFIG.dwc.pkmn_gts.wrapper_token_ttl_secs` |
| `UNISPY_PKMN_PLAZA_BIND` | `CONFIG.dwc.pkmn_plaza.bind` |
| `UNISPY_PKMN_PLAZA_INTERNAL_TOKEN` | `CONFIG.dwc.pkmn_plaza.internal_token` |
| `UNISPY_PKMN_PLAZA_KEY` | `CONFIG.dwc.pkmn_plaza.key` |
| `UNISPY_PKMN_PLAZA_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.pkmn_plaza.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_PLAZA_WRAPPER_TOKEN_TTL_SECS` | `CONFIG.dwc.pkmn_plaza.wrapper_token_ttl_secs` |
| `UNISPY_PKMN_VLDT_BIND` | `CONFIG.dwc.pkmn_vldt.bind` |
| `UNISPY_PKMN_VLDT_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.pkmn_vldt.max_requests_per_sec_per_ip` |
| `UNISPY_PKMN_VLDT_RESPONSE_TAIL_HEX` | `CONFIG.dwc.pkmn_vldt.response_tail_hex` |
| `UNISPY_PKMN_VLDT_SIGNATURE_HEX` | `CONFIG.dwc.pkmn_vldt.signature_hex` |
| `UNISPY_PT_BIND` | `CONFIG.gamespy.pt.bind` |
| `UNISPY_PUBLIC_API_BIND` | `CONFIG.common.public_api.bind` |
| `UNISPY_PUBLIC_API_SERVICE_TOKEN` | `common/credentials/common/public_api.service_token` |
| `UNISPY_PUBLISHERS_SERVICES` | `deployments.py / publishers.services` |
| `UNISPY_RELAY_API_URL` | `CONFIG.common.relay.api_url` |
| `UNISPY_RELAY_CONFIG` | `CONFIG.common.relay.config` |
| `UNISPY_RELAY_NAT_HOST` | `CONFIG.common.relay.nat_host` |
| `UNISPY_RELAY_QR_HOST` | `CONFIG.common.relay.qr_host` |
| `UNISPY_REMOTE_AUTH_TOKEN_TTL_SECS` | `CONFIG.dwc.remote_auth.token_ttl_secs` |
| `UNISPY_SAKE_FILE_MAX_UPLOAD_BYTES` | `CONFIG.gamespy.sake.file_max_upload_bytes` |
| `UNISPY_SAKE_FILE_OWNER_QUOTA_BYTES` | `CONFIG.gamespy.sake.file_owner_quota_bytes` |
| `UNISPY_SAKE_FILE_REQUIRE_SESSION` | `CONFIG.gamespy.sake.file_require_session` |
| `UNISPY_SCE_DNAS_ADMIN_TOKEN` | `CONFIG.sce.sce_dnas.admin_token` |
| `UNISPY_SCE_DNAS_BIND` | `CONFIG.sce.sce_dnas.bind` |
| `UNISPY_SCE_DNAS_MASTER_SEED_FILE` | `common/credentials/sce/sce_dnas.master_seed_file` |
| `UNISPY_SCE_DNAS_MATERIAL_FILE` | `CONFIG.sce.sce_dnas.material_file` |
| `UNISPY_SCE_DNAS_SIG_TOKEN_PREFIX` | `CONFIG.sce.sce_dnas.sig_token_prefix` |
| `UNISPY_SCE_SERVICES` | `CONFIG.sce.sce.services` |
| `UNISPY_WEBSERVICES_TLS` | `CONFIG.gamespy.webservices.tls` |
| `UNISPY_WIICONNECT24_BIND` | `CONFIG.dwc.wiiconnect24.bind` |
| `UNISPY_WIICONNECT24_HASH_KEY` | `CONFIG.dwc.wiiconnect24.hash_key` |
| `UNISPY_WIICONNECT24_INTERNAL_TOKEN` | `CONFIG.dwc.wiiconnect24.internal_token` |
| `UNISPY_WIICONNECT24_MAIL_INTERVAL_MINUTES` | `CONFIG.dwc.wiiconnect24.mail_interval_minutes` |
| `UNISPY_WIICONNECT24_MAX_REQUESTS_PER_SEC_PER_IP` | `CONFIG.dwc.wiiconnect24.max_requests_per_sec_per_ip` |
