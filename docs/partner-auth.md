# Partner authentication

UniSpy accepts preauthenticated identities from a trusted issuer, for example
[Nintendo NAS](dwc/README.md) or [EA FESL](ea/sessions.md). One PostgreSQL database is enough.
A separate provider can also answer Ed25519-signed HTTP requests. No issuer,
private key, listener or external account is enabled by this migration.

## Upgrade

Back up the database and stop writers. On an existing installation where
`common.partner_issuers` is absent, run the following **once** as the owner.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/protocol_schemas.sql
```

The script recognizes the original schema, the split schema and an existing
GameSpy services installation. The transaction adds four common registry
tables, two GameSpy identity tables and `common.frontend_info.instance_id`.
Grant the application role the required table and sequence privileges if
it differs from the owner. Upgrade Python dependencies in requirements.txt.
Restart the backend before the frontends. New installations use common/init.sql
or the existing Compose initialization. Do not load seed data on upgrade.

## Local issuer

Register a trusted issuer and at least one partner and namespace pair. Use
specific game names when possible. An empty game_names array permits all
titles. This example permits a single test title.

```sql
BEGIN;
INSERT INTO common.partner_issuers (issuer) VALUES ('nas');
INSERT INTO common.partner_rules (issuer, partner_id, namespace_id, game_names)
VALUES ('nas', 11, 16, ARRAY['gmtest']);
COMMIT;
```

After the issuer authenticates the player, its Python backend can call
`backends.services.partner_auth.service.issue` in its own SQLAlchemy
transaction. Supply db, issuer, partner_id, namespace_id and a stable
account_key. Optional values include profile_key, nick, uniquenick and ttl
in seconds (default 300, maximum 86400). Return the opaque token and challenge
to the authenticated client over a protected channel. The database stores
a SHA-256 token digest and the challenge. Restrict access to these rows.
Call revoke(db, token) to prevent further exchanges. Existing GP tickets and
web sessions have separate lifetimes. Keep expired or revoked records until
their retention window has passed.

GameSpy validates the protocol proof before mapping accounts. GPCM returns a
GP ticket and the resolved IDs when requested by the SDK. GPSP uses the GP
ticket. PeerChat LOGINPREAUTH accepts a live GP ticket or a token with its
matching challenge. WebServices LoginRemoteAuth creates a game-bound session.
The provider's signed context supersedes placeholder SDK IDs. Account mappings
use the issuer, partner ID and account key. Profiles additionally use namespace
and persona. A matching nickname or email never merges accounts. Managed
accounts cannot log in by a local password or change their credentials via GP.

## External resolver

On the GameSpy backend, register the issuer and rules above with a trusted
resolver_url. Use HTTPS or an isolated service network. Signatures protect
integrity, while TLS protects token confidentiality. Configure both sides
with separate Ed25519 signing keys. Store **only public keys** in
`common.partner_keys`. Each row specifies issuer, purpose, key_id, public_key,
enabled and optionally not_before and not_after for rotation. Use lowercase
key IDs with up to 32 ASCII letters, digits, underscores or hyphens. Keys
accept unpadded base64url or hex. Keep private keys in the runtime secret store.

| Process | Environment variables | Trusted public key rows |
| --- | --- | --- |
| GameSpy caller | backend.json → options.partner_auth.resolver_request_key_id and backend.json → options.partner_auth.resolver_request_private_key | purpose = response |
| Provider | backend.json → options.partner_auth.resolver_issuer, backend.json → options.partner_auth.resolver_response_key_id and backend.json → options.partner_auth.resolver_response_private_key | purpose = request |

The provider serves POST /internal/partner-auth/resolve for that issuer's
local grants only. It checks the signature over the exact JSON body, key
validity and a five-minute clock tolerance. Redis atomically claims the nonce
for the full replay window. Keep clocks synchronized. Responses bind the
nonce and token digest and expire with the grant. Bodies are limited to
16 KiB. The caller never follows redirects or broadcasts tokens to multiple
providers. If several issuers share a namespace and a client supplies no
unambiguous route, use a locally issued grant or a GP ticket for that client.
Disabled issuers, revoked grants, unknown signing keys and out-of-policy
titles fail authentication. The backend looks up policy on each exchange.

### Resolver migration

Upgrade both peers together. The signature covers the complete POST body,
including `info` and `data`. Move the existing token, nonce and optional
partner and namespace IDs under `data`. The Python caller derives the server
UUID from its signing key ID and advertises backend.json → options.partner_auth.source_ip
and backend.json → options.partner_auth.source_port (defaults 127.0.0.1 and 8080).
Only the signed identity and grant policy authorize a request.
