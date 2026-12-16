# Neverwinter Nights master server

NWMaster supports the BioWare UDP protocol used by Neverwinter Nights 1 and 2. Apply the publisher schema migration once. The shared gateway routes `NWMaster` to the Python backend and PostgreSQL schema `bioware`. Both processes need the same private `shared.json → options.gateway.rpc_token`.

## Listener

Run `python -m frontends.deployments.publishers` with `src` on the Python path. For a local test with both game ports, configure the frontend as follows.

```sh
# frontend.json → options.publishers.services = NWMaster
# bioware.json → options.nwmaster.bind = 127.0.0.1:5121
# bioware.json → options.nwmaster.bind_extra = 127.0.0.1:6121
```

The primary port defaults to 5121. Additional binds accept comma-separated addresses. Replies go to the observed source endpoint from the receiving socket. Invalid datagrams, acknowledgments and server-direction messages are ignored.

## Protocol and storage

| Request | Behavior |
| --- | --- |
| BMMA | Sends an eight-character challenge in BMDA |
| BMCA, BMCC | Checks name availability, issues a public key, then verifies the enrollment proof. Identical retries succeed. Conflicts return 0x82 |
| BMPA | Verifies the client salt and password proof. A successful BMPR is followed by BMRB and optionally BMMB |
| BMST, BMSU, BMHB, BMMO | Registers a game server or refreshes status, heartbeat and module metadata |
| BMAU, BMDC | Records the observed host, public key IDs and game port. Disconnects remove matching players from that server. An empty disconnect list deregisters the server |
| BMBA, BMBC, BMBE | Adds, removes or lists buddies. Presence follows the registered port and offline buddies use zero address and port. Each entire list must fit one 65,507-byte datagram |
| BMFG, BMBI | Stores and reads an expiring availability value |

Use lowercase fields under `bioware.json → options.nwmaster` or `backend.json → options.nwmaster` as listed in the configuration index. Set `CREATION_KEY_FILE` on the publisher frontend and the remaining settings in this table on the backend.

| Suffix | Default or behavior |
| --- | --- |
| GAME_VERSION, MOTD | Version 1.69, no welcome message |
| ACCOUNTS | Optional comma-separated `name:md5_hex` entries. The backend seeds a missing entry on first lookup and preserves existing records |
| CREATION_KEY_FILE | Optional path to a private 512-bit RSA key with exponent 65537. A single publisher frontend generates a temporary key by default. Multiple workers must share this key file or keep both creation steps on one worker |
| SERVER_TTL_SECS, UNREGISTERED_PRESENCE_TTL_SECS, AVAILABILITY_TTL_SECS | Each defaults to 300 seconds |
| MAX_SERVERS, MAX_PRESENCE, MAX_AVAILABILITIES | 16384, 65536 and 65536 respectively |

The backend stores accounts, buddies and public key records in `biomaster_accounts`, `biomaster_buddies` and `biomaster_cdkeys`. The other three tables contain expiring state shared across workers. Requests reclaim expired capacity as needed.

## Compatibility limits

Use a trusted network and dedicated test credentials. The original clients require legacy 512-bit RSA, MD5 and plaintext enrollment email. Treat the account digest as a password equivalent. Keep the private key, account settings and database backups confidential. The buddy and availability requests carry no authenticated session identifier. Restrict access to the UDP listeners accordingly.

The public key registry admits previously unseen IDs and honors `status='banned'`. It cannot establish game ownership or check a CD-key proof against the original publisher's private records. The backend stores public IDs only. To bound per-datagram work, name and public ID fields are limited to 256 bytes, email and module fields to 1024 bytes, and client key lists to 64 entries. Storage failures do not produce successful validation replies.

Run `python -m unittest tests.integration.bioware.nwmaster.publisher_nwmaster_tests` in the disposable PostgreSQL test environment. The suite covers synthetic enrollment proofs, conflicting retries, login, server and buddy lifecycles, list limits, bans and expiry.
