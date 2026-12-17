# Medius account and universe services

Run the SCE migration in `common/migrations/sce.sql` once on an existing UniSpy database. New installations include it in `common/init.sql`. The TCP listeners pass complete SCE-RT frames to the Python backend. Connection state lives in the unlogged `sce.medius_connections` table. Restrict access to the backend and that table because active connections carry temporary encryption and session keys.

## Configuration

| Listener | Default port | Purpose |
| --- | --- | --- |
| MUIS | TCP 10071 | Universe selection, SVO addresses and news |
| MAS | TCP 10075 | Session start, registration, login, logout and handoff to MLS |
| MUISApi | HTTP 8171 on loopback | Administrative reads and wide-stat updates |

On the SCE frontend, set `sce.json → options.medius.rsa_n` and `sce.json → options.medius.rsa_d` to the decimal modulus and private exponent for the client's legacy 512-bit key pair with public exponent 17. Keep this material outside source control. PS2 key exchange fails closed without matching keys. For PS3 MAS 1.12+ supply a binary ServerHello payload template via `sce.json → options.mas.ps3_hello_file`. Each PS3 socket receives a new public modulus at offset `0x194`. No keys or certificate templates ship with this implementation. These legacy wire formats and their short checksums are intended only for compatibility on trusted networks.

MAS permits first-login account creation by default. Set `sce.json → options.mas.auto_create_accounts=false` to require registration or provisioned names. Supply optional `private/sce.json → options.mas.users_file` entries as one username and password per line separated by a colon, or use comma-separated entries in `private/sce.json → options.mas.users`. Configured names are reserved and their database records are created at first login. Existing passwords take precedence. Passwords use salted PBKDF2-SHA256 with 600,000 iterations. Migrating old MD5 records requires a password reset.

Set the advertised endpoints using `sce.json → options.mas.mls_address`, `sce.json → options.mas.mls_port`, `sce.json → options.mas.nat_address` and `sce.json → options.mas.nat_port`. Defaults use loopback ports 10078 and 10070. Login tickets are bound to app id and session key. Closing MAS preserves the ticket for MLS. UYA clients can present this ticket on a plaintext MLS connection. Never expose the legacy plaintext path to an untrusted network. Logout and SessionEnd revoke it. `sce.json → options.mas.session_ttl_secs` defaults to 86400 seconds.

## Universe data

MUIS creates missing default records on first lookup for app ids 0, 10684, 10724 and 10444. A missing title falls back to app id 0. Set `sce.json → options.muis.mum_address`, `sce.json → options.muis.mum_port`, `sce.json → options.muis.max_users` and `sce.json → options.muis.svo_url` before first lookup, or edit `sce.muis_universes` directly. Defaults advertise loopback port 10075, 10000 users and an empty SVO address.

The HTTP API requires a Bearer token matching `sce.json → options.muis.http_token`. An unset token disables the API with HTTP 503. All routes support GET. Only the stats route accepts POST.

| Path | Parameters |
| --- | --- |
| `/accounts/{accountid}`, `/accounts/by-name/{username}` | Return id and username |
| `/accounts/{accountid}/stats` | GET takes `app_id`. POST replaces the array using JSON fields `app_id` and `wide_stats` |
| `/leaderboards/players` | `app_id`, zero-based `stat_index`, optional `start` and `size` up to 1000 |
| `/leaderboards/players/around/{accountid}` | `app_id` and `stat_index` |
| `/clans/{clan_id}`, `/clans/{clan_id}/members` | Read the MUIS clan directory |
| `/announcements`, `/universe/status` | `app_id` |

Killzone regions 10724 and 10444 share a stats array. App 10684 has its own array. MUIS clan data is independent of MLS clans. World counts come from MLS games and ready DME clients.
