# Medius Lobby Server and DME

Apply `common/migrations/sce.sql` once after the protocol schemas. The SCE gateway decrypts SCE-RT traffic, identifies commands and encrypts replies with the receiving socket’s negotiated keys. It validates all frames in a DME datagram before issuing RPCs. A multi-command datagram uses separate transactions in wire order. Run one listener process per service for TCP deliveries and co-locate the DME UDP endpoints with DME TCP. Both services use the MAS account, application, session key and access token held in PostgreSQL.

| Service | Listener | Advertised endpoint |
| --- | --- | --- |
| MLS | `UNISPY_MLS_BIND` TCP 10078 | `UNISPY_MLS_ADDRESS`, `UNISPY_MLS_PORT` |
| DME | `UNISPY_DME_BIND` TCP 10079 | `UNISPY_MLS_DME_ADDRESS`, `UNISPY_MLS_DME_PORT` |
| DME auxiliary | `UNISPY_DME_UDP_BIND` UDP 10079 | `UNISPY_DME_UDP_ADDRESS`, `UNISPY_DME_UDP_PORT` |
| NAT | `UNISPY_DME_NAT_BIND` UDP 10070 | `UNISPY_MLS_NAT_ADDRESS`, `UNISPY_MLS_NAT_PORT` |

Advertised IPv4 addresses default to loopback. Host registration uses `UNISPY_DME_ADDRESS`, `UNISPY_DME_PORT`, `UNISPY_DME_NAT_ADDRESS` and `UNISPY_DME_NAT_PORT`. For the encrypted handshake supply the same Medius key pair as MAS.

Set `UNISPY_MLS_CHANNELS` to comma-separated channel names and limits such as `Aquatos:256,Outpost:32`. Channels are seeded once per game. Optional metadata comes from `UNISPY_MLS_POLICY_FILE`, `UNISPY_MLS_LOCATION_NAME`, `UNISPY_MLS_SERVER_VERSION` and `UNISPY_DME_SERVER_VERSION`.

MLS supports channel and player lists, broadcast and whisper, game creation, password admission, normal and extended discovery, host reports, leader-only clans and metadata. As in the reference, ladder, buddy and clan invitation queries return empty or zero-filled results. Stats pushes and filters are acknowledged without persistent rankings or filtering. Session end leaves the lobby. MAS controls ticket revocation.

DME checks the registered world, host or admitted membership and credentials. Up to ten player slots can exchange broadcast, single and bit-list messages with receive flags. The auxiliary endpoint must have the TCP peer's IPv4 address. Once bound it stays fixed until reconnect. The NAT endpoint answers four-byte address probes and ignores NAT-init. Peer-to-peer host negotiation is unsupported.

Run `UNISPY_TEST_POSTGRES=1 python -m unittest tests.integration.sce.world.sce_world_tests` against the disposable CI database. These tests use synthetic clients and ephemeral keys.
