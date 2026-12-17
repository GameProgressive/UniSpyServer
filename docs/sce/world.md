# Medius Lobby Server and DME

Apply `common/migrations/sce.sql` once after the protocol schemas. The SCE gateway decrypts SCE-RT traffic, identifies commands and encrypts replies with the receiving socket’s negotiated keys. It validates all frames in a DME datagram before issuing REST requests. A multi-command datagram uses separate transactions in wire order. Run one listener process per service for TCP deliveries and co-locate the DME UDP endpoints with DME TCP. Both services use the MAS account, application, session key and access token held in PostgreSQL.

| Service | Listener | Advertised endpoint |
| --- | --- | --- |
| MLS | `sce.json → servers.MLS` TCP 10078 | `CONFIG.sce.mls.address`, `CONFIG.sce.mls.port` |
| DME | `sce.json → servers.DME` TCP 10079 | `CONFIG.sce.mls.dme_address`, `CONFIG.sce.mls.dme_port` |
| DME auxiliary | `sce.json → servers.DMEUDP` UDP 10079 | `CONFIG.sce.dme.udp_address`, `CONFIG.sce.dme.udp_port` |
| NAT | `sce.json → servers.DMENat` UDP 10070 | `CONFIG.sce.mls.nat_address`, `CONFIG.sce.mls.nat_port` |

Advertised IPv4 addresses default to loopback. Host registration uses `CONFIG.sce.dme.address`, `CONFIG.sce.dme.port`, `CONFIG.sce.dme.nat_address` and `CONFIG.sce.dme.nat_port`. For the encrypted handshake supply the same Medius key pair as MAS.

Set `CONFIG.sce.mls.channels` to comma-separated channel names and limits such as `Aquatos:256,Outpost:32`. Channels are seeded once per game. Optional metadata comes from `CONFIG.sce.mls.policy_file`, `CONFIG.sce.mls.location_name`, `CONFIG.sce.mls.server_version` and `CONFIG.sce.dme.server_version`.

MLS supports channel and player lists, broadcast and whisper, game creation, password admission, normal and extended discovery, host reports, leader-only clans and metadata. As in the reference, ladder, buddy and clan invitation queries return empty or zero-filled results. Stats pushes and filters are acknowledged without persistent rankings or filtering. Session end leaves the lobby. MAS controls ticket revocation.

DME checks the registered world, host or admitted membership and credentials. Up to ten player slots can exchange broadcast, single and bit-list messages with receive flags. The auxiliary endpoint must have the TCP peer's IPv4 address. Once bound it stays fixed until reconnect. The NAT endpoint answers four-byte address probes and ignores NAT-init. Peer-to-peer host negotiation is unsupported.

Run `CONFIG.unittest.test.postgres=1 python -m unittest tests.integration.sce.world.sce_world_tests` against the disposable CI database. These tests use synthetic clients and ephemeral keys.
