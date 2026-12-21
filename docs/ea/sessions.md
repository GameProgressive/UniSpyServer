# FESL and Theater

Apply the shared protocol schemas before `common/migrations/ea.sql`. Start the backend on a trusted network. To select both EA services, run the following in the project environment.

```sh
docker compose -f docker/compose/frontends/electronic_arts.yml up -d electronic-arts-fesl electronic-arts-theater
```

| Listener | Clients | Dedicated servers |
| --- | --- | --- |
| FESL TCP | 18270 | 18051 |
| Theater TCP and UDP | 18275 | 18056 |

For network deployments, enable FESL TLS on the frontend with `CONFIG.electronic_arts.fesl.tls=on`. The legacy login can contain plaintext credentials. Keep network traces and database access private. The backend advertises `CONFIG.electronic_arts.fesl.theater_host` (default `127.0.0.1`), `CONFIG.electronic_arts.fesl.theater_client_port` and `CONFIG.electronic_arts.fesl.theater_server_port`. Set these separately when overriding the listener addresses.

## Accounts and title data

On the player device run `PYTHONPATH=src python -m frontends.verification.prepare fesl < "$PRIVATE_ACCOUNT_FILE" > accounts.prepared.json` with a restrictive umask. Transfer the prepared file privately. Run `PYTHONPATH=src python -m backends.protocols.electronic_arts.fesl.provision < accounts.prepared.json` on the backend host. The command imports a private JSON array of up to 8 MiB. Invalid accounts and duplicate identifiers roll back the batch. The importer writes salted PBKDF2-SHA256 verifiers. Protect the source file separately.

- Each source account requires `user_id`, `account_profile_id`, `login`, `email`, `password`, `display_name`, `country` and at least one persona in `personas` with `profile_id` and `name`.
- Optional fields include `date_of_birth` with `day`, `month` and `year`, `game_features` and `entitlements`. The exact input types are defined in `src/backends/protocols/electronic_arts/fesl/provision.py`.
- `CONFIG.electronic_arts.fesl.login_crypto_private_key_file` points to a separate RSA PEM on the EA frontend for cached encrypted logins. Without this setting each process generates its own temporary key. Share a protected login key across EA frontend workers for persistent cached logins.
- Store ping sites and telemetry in `ea.fesl_title_data` under `CONFIG.electronic_arts.fesl.domain` (default `eagames`). Each ping site has `addr`, `name` and numeric `type`. The default lists and token are empty.
- `NuEntitleGame` and `NuEntitleUser` return legacy code 181. Only the operator provisions entitlements.

## GameSpy handoff

Set `CONFIG.electronic_arts.fesl.remote_auth_issuer`, `CONFIG.electronic_arts.fesl.gamespy_partnerid` and `CONFIG.electronic_arts.fesl.gamespy_namespaceid` on the backend and enable the corresponding issuer and rule in the [partner registry](../partner-auth.md). No issuer or account is seeded by default. `GameSpyPreAuth` issues a 32-character ticket and a 16-character challenge for the selected persona. The common registry stores the ticket hash. `CONFIG.electronic_arts.fesl.remote_auth_token_ttl_secs` accepts 1 to 86400 seconds and defaults to 86400. The backend permits 16 active tickets per persona and 16384 overall. Disabling an account blocks subsequent FESL transactions. Use the common registry to revoke existing grants.

## Lifetimes and routing

FESL tracks sequence numbers, the selected persona and login keys per socket. The default activity timeout is 240 seconds. Theater games and players belong to connection IDs issued by the gateway. Disconnection removes owned records and database leases expire after 3600 seconds by default if the gateway fails. Configure `CONFIG.electronic_arts.fesl.activity_timeout_secs` and `CONFIG.electronic_arts.theater.activity_timeout_secs` on the backend. Both protocols limit a single wire frame to 16 KiB.

Theater handles `CONN`, `USER`, `CGAM`, `GDAT`, `UGAM`, `EGAM`, `UPLA`, `PENT`, `PLVT`, `PING` and UDP `ECHO`. Joining returns `EGAM` followed by `EGEG` and pushes `EGRQ` to the host. Run the client and server listeners together in one frontend process for host delivery. Database state is shared across workers, while live socket routing is local to that process. Theater `USER` echoes legacy identity fields. Connection ownership governs mutations and a supplied player ID alone grants no control over an existing player.
