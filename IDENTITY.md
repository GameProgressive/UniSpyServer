# Deploying player identity

Use the matching UniSpyNet and UniSpyClient releases. Initialize a fresh database with common/init.sql. Back up existing data before replacing a deployment.

For a trusted LAN, use local mode on both sides. Start the Backend first. The device enrolls at POST /identity/local, then stores its assigned ID and rotating renewal credential under ~/.unispy/frontends per Backend URL. Use separate OS profiles for separate installations. Remove that deployment file to re-enroll after a reset. Set backend.tls to true for a TLS-enabled LAN endpoint.

For online play, set authentication.mode to unispynet and authentication.origin to the HTTPS UniSpyNet issuer. Give only the Backend write access to common/credentials/common/backend.ed25519 and persist it across restarts and workers. Never package this directory with a player installation. Compare the public key with the platform registration before approval. Read the assigned UUID from common.backend_identity. For Personal, configure backend.mode and backend.url in common/config/frontend.json and start Direct through UniSpyClient. Wait for JWT renewal after approval. A disabled deployment cannot renew.

An authenticated request carries info and data. A login response adds info alongside result.

```json
{"info":{"frontend_id":"<uuid>","instance_id":"<uuid>","server_id":"<uuid>","connection_id":"<uuid>","client_ip":"127.0.0.1","client_port":1234,"frontend_token":"<grant>","dpop_proof":"<online proof>","login_request_id":"<uuid>","authenticator":"<one-time code>"},"data":{}}
```

```json
{"info":{"client_session_id":"<uuid>","client_session_token":"<opaque>"},"result":{}}
```

Omit both the Authenticator and device proof locally. Renew leases every 30 seconds. Set authentication.session_timeout in seconds (default 180) and authentication.allow_concurrent as appropriate. Session expiry is independent of auxiliary socket closure. Keep request and response bodies out of access logs.

## Multiple workers

Use one public URL, one PostgreSQL database and the same authentication settings per cluster. Provision the same protected deployment key on all online workers before startup. Each registers its own instance. Use a load balancer supporting WebSocket upgrades. No session affinity or Redis is required. Configure authentication.heartbeat_interval in seconds. PostgreSQL stores leases, account links, session bindings and pending events. Notifications wake listeners and reconnecting Frontends acknowledge replayed events.

Use a stable login_request_id for retries. For Personal, reuse returned credentials across games and services within one launch. Each launch has a separate token. Service logout detaches a connection. POST /identity/sign-out revokes the shared session. Explicit account links control access to existing service accounts. Initial Personal online login without a code requires a pre-existing link and platform approval for linked login.

Upgrade all components together. Initialize a new Server database and transfer existing business data separately after backup. Do not run fresh initialization over live data. Re-enroll devices after an identity reset.

## Online enrollment

Register the exact external HTTPS origin with the platform administrator. Preserve the path and public scheme at the reverse proxy. The Frontend stores its private Ed25519 key under ~/.unispy/identity/device.ed25519. Protect the OS account and directory. Never package or share the key. On loss, revoke the old device and register a new one.

Before listener registration, POST /identity/challenge and /identity/bind over HTTPS. Both use a fresh proof in info. The second includes the returned nonce in info and in the signature. Each protected request uses a new proof covering the method, public target without query, timestamp, unique ID and access token hash. WSS signs the HTTPS upgrade target with GET and the socket nonce. This JSON transport adapts RFC 9449. Synchronize clocks. Proofs are valid for 60 seconds with 5 seconds of future tolerance. PostgreSQL retains replay IDs for two minutes.

Launch status is checked on first use of each JWT and cached in PostgreSQL for 30 seconds. Open sockets also recheck every 30 seconds. Allow up to about 60 seconds plus network time for socket revocation. Online checks fail closed after cache expiry. Local mode needs none of these steps.

## Public or LAN Shared Frontend

Personal is the default. For a standalone public deployment use the following common/config/frontend.json on the host.

```json
{
  "deployment": "shared",
  "service_origin": "https://net.example.org",
  "backend": {"mode": "unispynet", "url": "games.example.org"}
}
```

Run `python -m frontends.library.network.device_proof` from src as the service user. Give only the printed thumbprint to the UniSpyNet administrator for approval at POST /api/v1/admin/shared-frontends. Protect ~/.unispy/service/device.ed25519 separately from Personal keys. Run the usual standalone Frontend with the required game listeners. The service enrolls and renews without UniSpyClient. For a trusted LAN set backend.mode to local, omit service_origin and set authentication.allow_shared_local to true on all Backend workers. The default is false. Use a fresh Server schema including the new connection verifier and handoff table. Back up existing data first.

The host is trusted infrastructure with access to active credentials. A new socket starts without player credentials. A successful player login establishes its own binding. The cluster records short-lived verifiers for issued FESL login keys, partner tickets and GameSpy login tickets. Matching continuation on the same launch issues a distinct socket credential for the existing player session. Games that supply no usable continuation must authenticate again. Never identify players by IP or nickname. Keep raw game payloads out of hosted logs. Chat checks recipient sessions and QR retains its verified registration routing. A service exit detaches one connection. Global player sign-out ends that user's cluster session.
