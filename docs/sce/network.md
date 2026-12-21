# Sony network services

The tables in `common/database/sony_computer_entertainment.sql` belong to the backend.
Restrict the backend to trusted frontends.
Use the NP, SVO and DNAS containers to select these listeners. The NP and SVO names include their companion sockets.

| Service | Default ports | Frontend settings |
| --- | --- | --- |
| NP v15 | TLS 31313, UDP 3657 | sony_computer_entertainment.json → servers.NP, sony_computer_entertainment.json → servers.NPUDP |
| Warhawk SVO | HTTP 10058 and 10060 | sony_computer_entertainment.json → servers.SVO, sony_computer_entertainment.json → servers.SVOExtra |
| DNAS | HTTP 18111 on loopback | sony_computer_entertainment.json → servers.DNAS |

Use operator-controlled TLS identities. Keep the REST service and DNAS administration on trusted networks.
Protect logs and backups. The protocol bodies can carry passwords, cookies or private keys.

## NP

The TCP listener requires both certificate and key files. One frontend should own the NP peers
so it can deliver online status and friendship notifications. PostgreSQL stores local accounts,
PBKDF2 password hashes, relationships, current login leases and discovery data. A lost connection
expires after six minutes without a heartbeat. An IPv4 UDP probe updates the observed port only
for a live TCP account at the same IP. These legacy probes lack an independent identity check.

Set backend `CONFIG.sony_computer_entertainment.np.seed_servers=ABCD12345:2:1,ABCD12345:2:3` to supply server and world
IDs per nine-byte communication ID. Discovery fills missing lists with ID 1.
Registration closes the connection. Login opens a session for friend requests, removals,
blocks, discovery, peer signaling and unsigned local tickets. Tickets have no identity value
outside this compatibility service. Email verification, rooms and direct messages are unsupported.

## Warhawk SVO

The backend uses `CONFIG.sony_computer_entertainment.svo.domain` (host only, default 127.0.0.1) for links to port 10060
and `CONFIG.sony_computer_entertainment.svo.motd` for ticker text. Under `/WARHAWK_SVML/` it supports the redirect,
URI table, login page, account and SP login submissions, logout and ticker. Other entries in
the boot table are URI metadata. Requests require a 32-byte X-SVOMac header.
The name in the fixed body field provisions one local account per application.
The legacy MAC and echoed Sig cookie do not authenticate a user. Do not grant external access
based on this session. AuthKey digests expire after 24 hours.

## DNAS

The six regional POST paths use `/{eu,gai,us}-gw/v2.5_i-connect` and `/{eu,gai,us}-gw/v2.5_others`.
Use a dedicated external TLS proxy when the client requires TLS. The request limit is 64 KiB.
No title, root identity, key, error body or captured response ships with this service.
Missing operator data produces HTTP 503 when no valid response is available.

### Response catalog

To add or update catalog rows from a trusted directory, run this command with the backend
configuration and database permissions.

```sh
PYTHONPATH=src python -m frontends.publication dnas /path/to/catalog /path/to/dnas.prepared.json
PYTHONPATH=src python -m backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system.catalog /path/to/dnas.prepared.json
```

Supply `error-response.bin` at the root and optional files named
`<region>/<connect|others>/<16 lowercase hex title bytes>_<8 lowercase hex request kind>.bin`.
The loader validates entries before writing. Maximums are 4,096 templates, 1 MiB per file
and 64 MiB total. Connect templates must be at least 328 bytes. The import preserves rows
absent from this directory. Unknown requests receive the error body as image/gif.

### Registered titles

Use only material for your own local clients. Set `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.material_file` on the SCE frontend
to a protected JSON file with hexadecimal strings. Connect templates require envelope_key
(24 bytes) and envelope_iv (8 bytes). Registered connect generation also needs session_key
(8 bytes) and session_block (32 bytes). The extended short follow-up needs short_tail (32 bytes).

On the backend, set `common/credentials/sce/sce_dnas.master_seed_file` to a protected binary file of at least 32 random bytes.
The server reads all bytes, including any final newline. The seed derives registered keys
and wraps explicit keys with AES-GCM. Back up this file separately. A seed change requires
re-enrolling clients and importing explicit keys again.

Set `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.admin_token` to enable Bearer authorization. Use a trusted encrypted
channel to GET or POST `/dnas/titles` and DELETE `/dnas/titles/<id>`. POST accepts title_id
(16 lowercase hexadecimal characters), name (1–128 UTF-8 bytes), optional token_prefix
(one printable ASCII character, default `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.sig_token_prefix` or U), and
key_ref. The default is derived. Explicit mode requires key_ref set to explicit and
private_pem containing an operator-owned RSA-1024 PKCS#1 or PKCS#8 key.
Registry responses omit all key material. Updating or deleting a title invalidates its sessions.

Generated replies require an enrolled title. Follow-ups match live session state by token
or challenge, region and peer address for ten minutes. The service provides no universal signing
key. The legacy ciphers and RSA size are confined to this protocol.

## Tests

Use an isolated PostgreSQL database initialized with `common/init.sql`.

```sh
# CONFIG.unittest.test.postgres = 1
PYTHONPATH=src python -m unittest \
  tests.integration.sony_computer_entertainment.np.sce_np_tests tests.integration.sony_computer_entertainment.svo.sce_svo_tests tests.integration.sony_computer_entertainment.dynamic_network_authentication_system.sce_dnas_tests
```
