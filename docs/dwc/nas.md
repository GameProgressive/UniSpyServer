# Nintendo DWC NAS

NAS registers as `NAS` under protocol `dwc`. It accepts account and
service location requests on POST `/ac`, profanity checks on POST `/pr`
and connectivity probes on GET `/`. The listener limits bodies to 16 KiB.

## Deployment

Apply [the DWC migration](../../common/migrations/dwc.sql) after the
[partner registry](../partner-auth.md). Keep the backend
listener private. On the frontend, set `CONFIG.nintendo_wifi_connection.nintendo_wifi_connection.services=NAS,DLS1`
to run just those two Nintendo listeners. The default NAS port is 8090.
Override the address and port with `nintendo_wifi_connection.json → servers.NAS`. The frontend limits
requests per IP to 120 per second by default. Set
`CONFIG.nintendo_wifi_connection.nintendo_authentication_server.max_requests_per_sec_per_ip` to a positive integer to change it.

NAS login needs an explicitly trusted partner issuer. The migration leaves
this policy empty. For a disposable installation using the GameSpy SDK
test title, register a local issuer with the following SQL.

```sql
BEGIN;
INSERT INTO common.partner_issuers (issuer) VALUES ('nas');
INSERT INTO common.partner_rules (issuer, partner_id, namespace_id, game_names)
VALUES ('nas', 11, 16, ARRAY['gmtest']);
COMMIT;
```

Replace `gmtest` with the GameSpy title names permitted for your service.
Use a dedicated issuer for each NAS account population. If the issuer
already exists, check its rules and enabled state before making changes.
For an external GameSpy backend, use the signed resolver described in
[partner authentication](../partner-auth.md). The resolver is on the
backend only. Configure a single unambiguous route for these legacy tokens.

## Authentication

**The backend requires a password by default.** With `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.require_password=1`,
`acctcreate` requires a nonempty `passwd`. Each account stores a fresh
16-byte salt and a PBKDF2-HMAC-SHA256 digest with 600,000 iterations.
Both `login` and `svcloc` check the password. Existing accounts with no
password hash are denied. Enabling this setting does not invalidate
previously issued grants. Disabling it leaves protected accounts protected.

Explicitly setting `CONFIG.nintendo_wifi_connection.nintendo_authentication_server.require_password=0` matches the reference Rust behavior for clients
that omit credentials. New accounts ignore `passwd` in this mode. Anyone
who knows an unprotected NAS userid can use that account, so reserve this
mode for isolated compatibility testing. Modified Base64 provides no
confidentiality. Protect credentials and tokens in transit and restrict
access to the device metadata in `dwc.nas_profiles` and `dwc.nas_logins`.

| Action | Required fields in addition to the credential policy | Successful result |
| --- | --- | --- |
| acctcreate | None | 002 and a random positive 43-bit userid |
| login | userid, 11-character gsbrcd | 001, 32-character token and 8-character challenge |
| svcloc | userid, gamecd or gsbrcd | 007 and a service token |

A four-character gamecd defaults to the gsbrcd prefix. Login binds the
userid and branch-specific DWC name to partner 11 and namespace 16.
Different branches can use separate GameSpy profiles under one account.
The backend records token digests only. Service location tokens can select
DLS1 content by console date and grant no GameSpy privileges. Service 9000
returns `token`, while 9001 returns `servicetoken`. Both return `svchost`.
Other service codes receive `n/a` as the host.

## Backend options

| Setting | Default | Effect |
| --- | --- | --- |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.remote_auth_issuer | nas | Local issuer name matching the trusted rule |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.remote_auth_token_ttl_secs | 900 | Grant lifetime from 1 to 86,400 seconds. Falls back to CONFIG.nintendo_wifi_connection.remote_auth.token_ttl_secs when set |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.login_retention_secs | 3600 | Console time lookup window. Zero disables retention limits and cleanup |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.dls1_host | First request Host value | Set the DLS1 host and port visible to clients explicitly when deployed on a different endpoint |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.node_header | wifiappe1 | Node response header |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.profanity_terms | Empty | Comma or newline separated terms |
| CONFIG.nintendo_wifi_connection.nintendo_authentication_server.profanity_file | Empty | Additional UTF-8 terms loaded on first use. Restart after updates |

Each successful login or service location request removes a batch of up
to 64 stale records, preserving unexpired grants. Grant expiry is checked
independently of cleanup. The backend records the frontend-observed peer
IP in place of the console's self-reported address.

For profanity checks, separate words with tabs. Terms match normalized
alphanumeric substrings, ignoring case and punctuation. A region prefix
limits a term to any subset of A, C, E, J, K and P. For example,
`blocked,JP:regionalword` applies the first term everywhere and the second
in J and P. The reply contains a bit string per region plus the aggregate
`prwords` flags.
