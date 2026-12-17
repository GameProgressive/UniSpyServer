# UniSpy service boundaries

Each Python service ships with its own package and `src/core`. A frontend
translates client packets into shared models and serializes responses.
The backend handles business logic, persistence and service lifecycle.
Both services communicate over the network. Neither imports the other.

## Imports and test layout

Use relative imports within a service, including its applications and
contracts. Import other services, shared libraries and Core by absolute
package name. Versioned protocols and individual Web Services modules
have separate boundaries. Run `python scripts/ci/import_style.py` from
the repository root to check static imports.

Keep packet parsing, serialization, encryption, transport and mock boundary
tests under `src/frontends/tests/<platform>/<service>/`. They run with only
the frontend and Core packages on the project import path. Use
`PYTHONPATH=src python -m frontends.tests.test_runner` to run them locally.
Pass `--list` to inspect discovered modules.

Keep business rules, persistence and backend API tests under
`src/backends/tests/<platform>/<service>/`. Use shared Core types for
request data, enums and exceptions. Run `PYTHONPATH=src python -m backends.tests.test_runner`
locally or add `--list` to inspect discovery. Tests requiring disposable
PostgreSQL are opt-in outside CI.

Place tests exercising both sides under `src/tests/integration/<platform>/<service>/`.
This includes parsing client packets before calling a backend handler.
Integration tests can reuse frontend packet fixtures and backend helpers.
Transaction helpers live in `tests.integration.support`.
Use `PYTHONPATH=src python -m tests.test_runner --integration-only` to list
integration suites. Omitting the flag lists backend and integration suites.

CI runs the frontend, backend and integration suites in separate processes
and combines coverage. Only integration tests have both application packages
on the project import path. Each runner discovers `*_tests.py` recursively
and lists manual exceptions explicitly. Run legacy replays that write data
only against disposable databases with the required fixtures.

## Business requests and events

Frontend listeners terminate native encryption, framing and parsing. They
send business commands as JSON over the existing REST endpoints. Keep
opaque content (files, saved games and relay payloads) separate from routing
fields. Legacy GameSpy models may retain an empty raw request field or HTTP
metadata. A response can include deliveries to other live connection IDs.

Chat, Query Report and BFMC clan subscriptions receive asynchronous events
over WebSocket. Client application messages close a subscription with code
1008. Heartbeats, commands and writes use HTTP. Backend workers exchange events through PostgreSQL LISTEN/NOTIFY. The optional QUIC tunnel and local UDP forwarding carry
transport traffic independently of these business APIs.

Keep the REST endpoints private and protect traffic between hosts. Commands
can contain plaintext credentials. Exclude request and response bodies from
logs. Password verification, server-issued signatures, database key wrapping
and reads of historical records remain backend responsibilities.

## Adding a protocol

1. Define the Pydantic request fields, validation, results, enums and error
   data in `src/core/contracts/<protocol>`. Keep protocol versions separate.
   Common data types live in `base.py`, `http_data.py` and `websocket.py`.
2. Implement `gs_parse` on a frontend subclass of the shared request.
   Keep wire encoding and error rendering in the frontend. Existing frontend
   import paths re-export shared results and enums for compatibility.
3. Type the backend request envelope with the shared request class. Raise
   shared exceptions. Keep SQLAlchemy sessions and router dependencies local
   to the backend. Keep socket ownership and SDK-specific parsing local to
   the frontend.
4. Add a round-trip test and a packet replay. Verify both successful and
   failed responses. See `src/frontends/tests/library/transport/shared_contract_tests.py`.

In backend request modules, import `backends.library.abstractions.contracts`
as `lib`, `core.contracts.base` as `core` and the matching request module
as `fnt`. Use `fnt_<service>` when several request modules share a file.
Each service defines a RequestBase subclass of lib.RequestBase. Concrete
requests specialize only the data field. The envelope inherits info from
lib.RequestBase. For example, Chat NICK uses `core.contracts.chat.requests.NickRequest`.
The frontend parser produces a subclass, and the backend validates JSON
into the plain shared class without importing the parser.

## Checks

Run `python scripts/ci/architecture.py` from the repository root. The check
includes function-local imports and literal dynamic imports. Integration
tests may import both services. Live CI jobs expose only one service and
core to each Python process via separate search paths. See [CI](ci-cd.md)
for disposable service requirements.

## Shared network library

Import generic TCP, UDP, HTTP and WebSocket support from `frontends.library`.
Use ServerParams to set worker limits and shutdown grace. Supply a connection
subclass for framing or a socket handler for a raw transport. Each protocol
keeps its parser, message boundaries and error mapping. The GameSpy imports
remain available as adapters. The common library cannot import a protocol.

ServiceBase accepts a ServerConfig or a configuration key. The frontend
registers its protocol, stable server ID, service name, listening endpoint
and process instance with the backend. Every 30 seconds the backend records a heartbeat
using PostgreSQL UTC time. Discovery reports the current owner as online
only while its heartbeat is less than 90 seconds old. A new registration
supersedes the previous instance. Stale heartbeats return HTTP 409.
An explicit shutdown revokes only the owning instance. Database records
remain available for offline discovery. PostgreSQL also handles replay protection, notifications and readiness checks.

Use POST /services with optional protocol, name, server_id and online filters.
POST /services/common/SSLEdge with data.online=true returns active SSL Edge instances.
Keep discovery and backend REST on a trusted network. The unused public
/token placeholder has been removed. Per-protocol provider identities use
[signed partner authentication](partner-auth.md). See [SSL Edge](ssl-edge.md)
for certificate selection and deployment.

## Nintendo DWC

The [DWC launcher](dwc/README.md) uses the common service lifecycle and
the dwc protocol identifier. The frontend owns HTTP framing, socket peer
identity, request size limits and one-frame Global Terminal TCP connections.
Shared Pydantic models preserve binary requests and responses across the
private REST API. The backend dispatches to DWC handlers, each
with a single SQLAlchemy transaction. GameStats2 routes Pokémon requests
locally. NAS issues scoped grants through the partner authentication service.

## Additional protocol listeners

Protocols live under `frontends/<family>/protocols/<module>`. Each leaf
owns abstractions, aggregates, applications and contracts following the
Presence Search Player layout. Its directory.py implements PSP searches
only. Shared Query Report and SOAP sockets belong to the parent service.
Server Browser has separate versioned listeners. Transport-only SSL Edge
and relay processes remain separate from game protocols.

The [listener runtime](protocols.md) accepts only the named listeners in
`core.contracts.listeners`. Socket framing, TLS, peer addresses and bounded
reads live in the frontend. The frontend assigns opaque connection IDs and
sends a binary-safe shared model to a private REST endpoint.
The backend handles each business command in a database transaction.
It returns a typed response with optional deliveries. TCP destinations
must be live handles in the same frontend group. UDP replies use sockets
already bound for that protocol. Run cooperating listeners together.
The NATNEG-hosted [session relay](publishers/urs.md) reactor forwards admitted datagrams
locally after a trusted allocation.

The runtime resolves service classes from the listener registry. The
service client selects a switcher. Each handler declares its request,
result and response types. Stateful protocols inject a connection-bound
REST sender so one socket can carry several independently validated commands.
Medius channel state and codecs live in `frontends/sony_computer_entertainment/library/medius`.
DWC has its own listener registry and shared Pokémon codecs.

The publishers Compose profile runs `python -m frontends.deployments.publishers`.
This group starts GameSpy, BioWare, Activision, Team17 and Public API
listeners without owning their protocol code. The combined launcher and
service selection is configured in the JSON files under `common/config/`.
For a standalone module use, for example,
`python -m frontends.electronic_arts.protocols.fesl.applications.server_launcher`.
This starts all listeners belonging to that module.

## Backend protocol packages

Each service under `src/backends/protocols/<family>` owns four modules.
Server Browser uses one package per version.

- `requests.py` defines and validates the inbound contract.
- `handlers.py` uses `HandlerBase` to coordinate validation, data operations,
  result construction and response construction. Use `handle_in_session` when
  composing operations inside the caller's transaction.
- `responses.py` declares the response type used by the handler. Payloads
  travel in `DataResponse.result`. Acknowledgements use `OKResponse`.
- `data.py` contains persistence operations or the service's external data access.
  Shared stores and protocol codecs can be used by several services.

Keep package initializers free of business logic. Register routes in
`src/backends/routers/<family>`. Shared registration and partner authentication
live under `common`. Run `python scripts/ci/architecture.py` from the repository
root to check package boundaries, module presence and direct storage calls.

### Internal HTTP migration

Deploy the backend, frontends, service discovery clients and probes together.
Every application HTTP route requires POST with exactly two top-level keys.
The frontend populates `info` with the listener UUID and socket peer. Service
tasks use the listener address and port. Business fields go inside `data`.
WebSocket connections carry real-time events. No new frontend token is required.

```sh
curl -fsS http://127.0.0.1:8080/services -H 'Content-Type: application/json' \
  --data '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":{"online":true}}'
```

For /health, /health/live and /health/ready use an empty object for data.
For /services/register, /services/heartbeat and /services/unregister send
config and instance in data. For SAKE file transfers send metadata and a
URL-safe base64 payload in data. Download responses remain binary.

### PostgreSQL notifications

Chat and Query Report each use a dedicated LISTEN connection per backend
worker. Each authenticated BFMC subscription uses one more. Use direct
connections or session pooling. Budget these in addition to the SQLAlchemy
pool. A notification carries a UUID, so large messages and repeated messages
in one transaction work without exposing the body to every database listener.
Workers read the body from common.broker_events. Events expire after five
minutes and subsequent writes prune expired rows in batches. Delivery is
best effort. Listeners reconnect but do not replay missed notifications.

### Shared chat service

`backends.services.chat.service.ChatService` runs inside the backend.
Each membership adapter binds one authenticated user and one transaction.
The service looks up the channel, optionally creates it, evaluates admission
and writes membership only on success. The caller commits or rolls back.
Protocol adapters supply scoped recipients and encode the returned routes.
A missed private lookup produces no channel delivery.

| Behavior | GameSpy PeerChat | SCE MLS |
| --- | --- | --- |
| Membership | Create missing channels, enforce invites and bans | Lock an existing lobby, count other players and enforce capacity |
| Broadcast | One event per frontend, then local fan-out | One delivery per live connection except the sender |
| Private message | Registered nickname to frontend and TCP endpoint | Account in the same application, even outside the lobby |
| Delivery | PostgreSQL broker and WebSocket | Medius response deliveries |

GameSpy and SCE retain their own identities, wire formats and session
lifecycles. The shared code does not bridge messages between protocols.

The common schema holds the original protocol tables. Read-only views
`common.chat_channels` and `common.chat_members` expose a shared directory.
Join on protocol, application and channel_id together. These views omit
passwords, tokens and network endpoints. Restrict access to trusted backend
roles. Protocol visibility rules still apply to public listings.

GP resolves the authenticated namespace's contacts through ChatService.
Either direction of a block suppresses messages, invites and status updates.
The GPCM frontend delivers to verified local sessions in that namespace.
RoomDirectory manages ChatClub ownership, quotas and title conflicts.
The Arcade adapter retains subscription checks, private password encryption
and channel name generation. Directory entries do not create live sessions.
