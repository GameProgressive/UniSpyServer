# Sony network services

Apply the SCE migration once. The tables in `common/migrations/sce/network.sql` belong to the backend.
Set the same `shared.json → options.gateway.rpc_token` on the private backend and frontend.
Set `sce.json → options.sce.services=NP,SVO,DNAS` to select these listeners. The NP and SVO names include their companion sockets.

| Service | Default ports | Frontend settings |
| --- | --- | --- |
| NP v15 | TLS 31313, UDP 3657 | sce.json → options.np.bind, sce.json → options.np.udp_bind, sce.json → options.np.tls_cert, sce.json → options.np.tls_key |
| Warhawk SVO | HTTP 10058 and 10060 | sce.json → options.svo.bind, sce.json → options.svo.bind_extra |
| DNAS | HTTP 18111 on loopback | sce.json → options.sce_dnas.bind |

Use operator-controlled TLS identities. Keep the RPC service and DNAS administration on trusted networks.
Protect logs and backups. The protocol bodies can carry passwords, cookies or private keys.

## NP

The TCP listener requires both certificate and key files. One frontend should own the NP peers
so it can deliver online status and friendship notifications. PostgreSQL stores local accounts,
PBKDF2 password hashes, relationships, current login leases and discovery data. A lost connection
expires after six minutes without a heartbeat. An IPv4 UDP probe updates the observed port only
for a live TCP account at the same IP. These legacy probes lack an independent identity check.

Set backend `sce.json → options.np.seed_servers=ABCD12345:2:1,ABCD12345:2:3` to supply server and world
IDs per nine-byte communication ID. Discovery fills missing lists with ID 1.
Registration closes the connection. Login opens a session for friend requests, removals,
blocks, discovery, peer signaling and unsigned local tickets. Tickets have no identity value
outside this compatibility service. Email verification, rooms and direct messages are unsupported.

## Warhawk SVO

The backend uses `sce.json → options.svo.domain` (host only, default 127.0.0.1) for links to port 10060
and `sce.json → options.svo.motd` for ticker text. Under `/WARHAWK_SVML/` it supports the redirect,
URI table, login page, account and SP login submissions, logout and ticker. Other entries in
the boot table are URI metadata. Requests require a 32-byte X-SVOMac header.
The name in the fixed body field provisions one local account per application.
The legacy MAC and echoed Sig cookie do not authenticate a user. Do not grant external access
based on this session. AuthKey digests expire after 24 hours.

## DNAS

The six regional POST paths use `/{eu,gai,us}-gw/v2.5_i-connect` and `/{eu,gai,us}-gw/v2.5_others`.
Use the [SSL edge](../ssl-edge.md) when the client requires TLS. The request limit is 64 KiB.
No title, root identity, key, error body or captured response ships with this service.
Missing operator data produces HTTP 503 when no valid response is available.

### Response catalog

To add or update catalog rows from a trusted directory, run this command with the backend
configuration and database permissions.

```sh
PYTHONPATH=src python -m backends.protocols.sce.dnas.catalog /path/to/catalog
```

Supply `error-response.bin` at the root and optional files named
`<region>/<connect|others>/<16 lowercase hex title bytes>_<8 lowercase hex request kind>.bin`.
The loader validates entries before writing. Maximums are 4,096 templates, 1 MiB per file
and 64 MiB total. Connect templates must be at least 328 bytes. The import preserves rows
absent from this directory. Unknown requests receive the error body as image/gif.

### Registered titles

Use only material for your own local clients. Set `sce.json → options.sce_dnas.material_file` on the SCE frontend
to a protected JSON file with hexadecimal strings. Connect templates require envelope_key
(24 bytes) and envelope_iv (8 bytes). Registered connect generation also needs session_key
(8 bytes) and session_block (32 bytes). The extended short follow-up needs short_tail (32 bytes).

On the backend, set `backend.json → options.sce_dnas.master_seed_file` to a protected binary file of at least 32 random bytes.
The server reads all bytes, including any final newline. The seed derives registered keys
and wraps explicit keys with AES-GCM. Back up this file separately. A seed change requires
re-enrolling clients and importing explicit keys again.

Set `sce.json → options.sce_dnas.admin_token` to enable Bearer authorization. Use a trusted encrypted
channel to GET or POST `/dnas/titles` and DELETE `/dnas/titles/<id>`. POST accepts title_id
(16 lowercase hexadecimal characters), name (1–128 UTF-8 bytes), optional token_prefix
(one printable ASCII character, default `sce.json → options.sce_dnas.sig_token_prefix` or U), and
key_ref. The default is derived. Explicit mode requires key_ref set to explicit and
private_pem containing an operator-owned RSA-1024 PKCS#1 or PKCS#8 key.
Registry responses omit all key material. Updating or deleting a title invalidates its sessions.

Generated replies require an enrolled title. Follow-ups match live session state by token
or challenge, region and peer address for ten minutes. The service provides no universal signing
key. The legacy ciphers and RSA size are confined to this protocol.

## Tests

Use an isolated PostgreSQL database prepared with the migrations.

```sh
# backend.json → options.test.postgres = 1
PYTHONPATH=src python -m unittest \
  tests.integration.sce.np.sce_np_tests tests.integration.sce.svo.sce_svo_tests tests.integration.sce.dnas.sce_dnas_tests
```
