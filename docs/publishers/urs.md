# UniSpy Relay Server

URS runs as a separate UDP service. Start it with `PYTHONPATH=src python -m frontends.relay.applications.server_launcher` or run `docker compose --profile urs up -d unispy_relay_server` from `docker/compose`. The Compose profile uses UDP 31000–31031. The GameSpy QUIC tunnel continues to use its own profile.

Upgrade the backend first. Stop the previous combined listener before starting URS to release its ports and registration. Sessions expire on restart. Move the existing URS listener entry to `common/config/relay.json` when upgrading custom configurations. Keep its UUID unique. The service registers as `relay/URS`.

The installer creates a shared token if missing. When deploying separate hosts, copy the same token securely to the backend and URS. Set the backend's `CommonUrsOptions.api_url` in `src/core/module_settings.py` to `http://unispy_relay_server:30720` and enable `allow_private_http` only on a trusted private Compose network. Set `advertise_ip` to the reachable UDP address on the relay. Rebuild the images after changing Python defaults. Leave the API URL unset for GameSpy local fallback.

Set a dedicated random `common/credentials/relay/urs.api_token` of at least 32 printable ASCII characters without spaces on the node and backend. Every control request needs this Bearer token. The default control bind is `127.0.0.1:30720`. Set `CONFIG.common.urs.api_url=http://127.0.0.1:30720` on the backend to enable allocation. For a remote API use a trusted HTTPS reverse proxy. Setting `CONFIG.common.urs.allow_private_http=1` also allows an IPv4 destination in 10/8, 172.16/12 or 192.168/16 on an isolated network. The backend resolves and pins the destination for each POST. An invalid URL, bad token or unavailable configured node fails allocation.

| Lowercase field in CONFIG.common.urs | Default | Meaning |
| --- | --- | --- |
| relay.json → servers.URS | 127.0.0.1:30720 | Private HTTP control endpoint |
| BIND_IP, ADVERTISE_IP | 0.0.0.0, 127.0.0.1 | UDP bind and address sent to players |
| PORT_START, PORT_END | 31000, 31999 | Inclusive UDP range, one port per session |
| NODE_ID, REGION | node-0, default | This node's identity |
| SESSION_TTL_SECS | 120 | Idle timeout renewed by admitted traffic |
| MAX_SESSIONS, MAX_PARTICIPANTS | 4096, 8 | Capacity also depends on available ports |
| MAX_PACKET_SIZE | 2048 | Maximum accepted datagram length |
| PACKETS_PER_SEC, BYTES_PER_SEC | 100000, 104857600 | Global forwarding limits |
| SESSION_PACKETS_PER_SEC, SESSION_BYTES_PER_SEC | 10000, 10485760 | Per-session limits |

Use `GET /v1/node` and `GET /v1/cluster/nodes` for the local node. Multi-node discovery, failover and region scheduling are unavailable. Region preference has no effect on local allocation.

Use `POST /v1/sessions` with JSON fields `protocol`, `kind` (pair, room, natneg or peerchat), optional `label`, `reuse_label`, `participants` (IPv4:port strings), `ttl_secs` and `max_participants`. The response includes session_id, relay_addr, relay_key, limits, initial and current endpoints and expiry. Use `GET` or `DELETE` on `/v1/sessions/{session_id}`. A trusted caller can explicitly confirm a UDP endpoint with `POST /v1/sessions/{session_id}/participants` and a JSON object containing `participant`.

## Shared protocol sessions

A trusted backend handler can call `backends.services.relay.allocate(info, request, session)` with a `core.contracts.relay.CreateRelay` request. The HTTP equivalent for an application with two known UDP endpoints is:

```json
{"protocol":"ea","kind":"pair","participants":["192.0.2.1:41001","192.0.2.2:41002"]}
```

Use `pair` for two distinct fixed endpoints. Use `room` for multiple endpoints and dynamic membership. Senders must use the registered address and port. Each initial endpoint must send a datagram before it can receive forwarded traffic. The coordinator can explicitly register room members. Generic sessions forward opaque UDP payloads. The application distributes the returned address to its players.

Reuse keys include protocol, session kind and label. The protocol field separates names, not permissions. Only trusted coordinators should have the control token. Existing GameSpy requests default to `gamespy` and retain `natneg` and `peerchat` modes.

## GameSpy compatibility

NATNEG keeps direct negotiation where possible. On fallback it allocates both observed endpoints with a cookie-bound label. Reuse requires identical initial membership. A matching SDK CONNECT_PING confirms a pending address. If the NAT changed its port, only an unambiguous pending IP can be remapped. Forwarding targets confirmed peers only.

PeerChat checks current room membership before returning a reusable relay allocation. TCP membership cannot identify a UDP socket. A trusted coordinator must register the participants separately. The relay key alone grants no forwarding rights. Without a URS URL, NATNEG handles fallback on its own listener. PeerChat can still use separately registered legacy relay records.

## Session leases

Apply the [database migrations](../database-migrations.md) and upgrade all backend workers before starting the updated listener. Set the backend URL in frontend.json and keep the backend port on a private network. The session relay requires the backend and PostgreSQL for creation, membership changes and renewal. The listener sends ClientInfo and data to `POST /Relay/Lease`. The legacy `POST /GameSpy/Relay/Lease` alias remains available. The public game packet format and the existing control API remain unchanged.

PostgreSQL scopes each lease to the listener and session ID. The backend checks the participant limit atomically. PeerChat and generic rooms permit explicit additions. For NAT negotiation the backend records the original pair and the frontend verifies the game ping and any source port remapping.

The UDP loop never waits for HTTP. Active rooms renew in batches of up to 128. During an outage the listener continues forwarding only until its last confirmed deadline. Recovery before that deadline can renew the same PostgreSQL lease. After expiry or PostgreSQL data loss, renewal cannot recreate it. Request a new allocation. Closing the listener releases its leases, with database expiry as the fallback after a crash. Each allocation removes up to 128 expired rows. Expiry takes effect independently of cleanup. Local NATNEG pairs also require PostgreSQL and the backend, even without a URS URL. They request a 30-second lease and use the NATNEG listener port unless a peer already uses it for another pair. Conflicting pairs use separate ports.

The backend assigns packet and byte limits when opening each session. The listener enforces these limits locally. The optional session relay also retains its node-wide safety limit.
