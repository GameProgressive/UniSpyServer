# Medius Lobby Server and DME

Apply `common/migrations/sce.sql` once after the protocol schemas. The SCE gateway decrypts SCE-RT traffic, identifies commands and encrypts replies with the receiving socket’s negotiated keys. It validates all frames in a DME datagram before issuing REST requests. A multi-command datagram uses separate transactions in wire order. Run one listener process per service for TCP deliveries and co-locate the DME UDP endpoints with DME TCP. Both services use the MAS account, application, session key and access token held in PostgreSQL.

| Service | Listener | Advertised endpoint |
| --- | --- | --- |
| MLS | `sce.json → options.mls.bind` TCP 10078 | `sce.json → options.mls.address`, `sce.json → options.mls.port` |
| DME | `sce.json → options.dme.bind` TCP 10079 | `sce.json → options.mls.dme_address`, `sce.json → options.mls.dme_port` |
| DME auxiliary | `sce.json → options.dme.udp_bind` UDP 10079 | `sce.json → options.dme.udp_address`, `sce.json → options.dme.udp_port` |
| NAT | `sce.json → options.dme.nat_bind` UDP 10070 | `sce.json → options.mls.nat_address`, `sce.json → options.mls.nat_port` |

Advertised IPv4 addresses default to loopback. Host registration uses `sce.json → options.dme.address`, `sce.json → options.dme.port`, `sce.json → options.dme.nat_address` and `sce.json → options.dme.nat_port`. For the encrypted handshake supply the same Medius key pair as MAS.

Set `sce.json → options.mls.channels` to comma-separated channel names and limits such as `Aquatos:256,Outpost:32`. Channels are seeded once per game. Optional metadata comes from `sce.json → options.mls.policy_file`, `sce.json → options.mls.location_name`, `sce.json → options.mls.server_version` and `sce.json → options.dme.server_version`.

MLS supports channel and player lists, broadcast and whisper, game creation, password admission, normal and extended discovery, host reports, leader-only clans and metadata. As in the reference, ladder, buddy and clan invitation queries return empty or zero-filled results. Stats pushes and filters are acknowledged without persistent rankings or filtering. Session end leaves the lobby. MAS controls ticket revocation.

DME checks the registered world, host or admitted membership and credentials. Up to ten player slots can exchange broadcast, single and bit-list messages with receive flags. The auxiliary endpoint must have the TCP peer's IPv4 address. Once bound it stays fixed until reconnect. The NAT endpoint answers four-byte address probes and ignores NAT-init. Peer-to-peer host negotiation is unsupported.

Run `unittest.json → options.test.postgres=1 python -m unittest tests.integration.sce.world.sce_world_tests` against the disposable CI database. These tests use synthetic clients and ephemeral keys.
