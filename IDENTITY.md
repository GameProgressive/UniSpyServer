# Deploying player identity

Use the matching UniSpyNet and UniSpyClient releases. Initialize a fresh database with common/init.sql. Back up existing data before replacing a deployment.

For a trusted LAN, use local mode on both sides. Start the Backend first. The device enrolls at POST /identity/local, then stores its assigned ID and rotating renewal credential under ~/.unispy/frontends per Backend URL. Use separate OS profiles for separate installations. Remove that deployment file to re-enroll after a reset. Set backend.tls to true for a TLS-enabled LAN endpoint.

For online play, set authentication.mode to unispynet and authentication.origin to the HTTPS UniSpyNet issuer. Give only the Backend write access to common/credentials/common/backend.ed25519 and persist it across restarts and workers. Never package this directory with a player installation. Compare the public key with the platform registration before approval. Read the assigned UUID from common.backend_identity. Configure backend.mode, backend.backend_id and backend.url in common/config/frontend.json and start Direct through UniSpyClient. Wait for JWT renewal after approval. A disabled deployment cannot renew.

An authenticated request carries info and data. A login response adds info alongside result.

```json
{"info":{"frontend_id":"<uuid>","instance_id":"<uuid>","server_id":"<uuid>","connection_id":"<uuid>","client_ip":"127.0.0.1","client_port":1234,"frontend_token":"<grant>","login_request_id":"<uuid>","authenticator":"<one-time code>"},"data":{}}
```

```json
{"info":{"client_session_id":"<uuid>","client_session_token":"<opaque>"},"result":{}}
```

Omit the Authenticator locally. Renew leases every 30 seconds. Set authentication.session_timeout in seconds (default 180) and authentication.allow_concurrent as appropriate. Session expiry is independent of auxiliary socket closure. Keep request and response bodies out of access logs.

## Multiple workers

Use one public URL, one PostgreSQL database and the same authentication settings per cluster. Provision the same protected deployment key on all online workers before startup. Each registers its own instance. Use a load balancer supporting WebSocket upgrades. No session affinity or Redis is required. Configure authentication.heartbeat_interval in seconds. PostgreSQL stores leases, account links, session bindings and pending events. Notifications wake listeners and reconnecting Frontends acknowledge replayed events.

Use a stable login_request_id for retries. Reuse the returned session credentials across games and services within that launch. Each launch has a separate token. Service logout detaches a connection. POST /identity/sign-out revokes the shared session. Explicit account links control access to existing service accounts. Initial online login without a code requires a pre-existing link and platform approval for linked login.

Upgrade all components together. Initialize a new Server database and transfer existing business data separately after backup. Do not run fresh initialization over live data. Re-enroll devices after an identity reset.
