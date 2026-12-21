# UniSpyServer architecture

A game speaks its original protocol to a frontend. The frontend translates packets into typed commands, the backend applies business rules, and PostgreSQL stores shared state. A game can keep its original wire format even when several platforms share the same backend service.

| Question | Start here |
| --- | --- |
| Where does code run? | [System architecture](#2-system-architecture) · [Deployment](#16-deployment-architecture) |
| How does a packet become a database operation? | [Chat NICK walkthrough](#8-protocol-processing) · [Object model](#9-request-result-and-response) |
| Why did startup fail with HTTP 409? | [Service lifecycle](#10-service-lifecycle) |
| How do players receive messages or game traffic? | [Events](#12-events-and-notifications) · [QUIC](#13-nat-traversal-and-quic-relay) |
| Where should a new feature go? | [Protocol checklist](#17-adding-a-protocol) · [Tests](#18-testing-architecture) |

## 1. Design principles

| Status | Scope |
| --- | --- |
| **Implemented** | Native game listeners, shared contracts, HTTP commands, WebSocket events, database transactions shared listener TLS, duplicate UUID rejection and optional relay paths. |
| **In progress** | Device-side frontend deployment. |
| **Implemented** | Optional UniSpyNet frontend JWTs, HTTPS and WSS with backend identity verification. |

Keep the game adapter small. Treat software on a player's device as user-controlled. The backend must validate each operation against authoritative state. Routing identifiers and embedded game compatibility keys provide no proof of account ownership.

## 2. System architecture

The frontend owns the game socket. Its location depends on the deployment. Solid arrows below carry runtime traffic. Dotted arrows show Python imports.

```mermaid
flowchart TD
    G["Game client"] <-->|Native packets| F["Protocol frontend"]
    F -->|HTTP POST| B["FastAPI backend"]
    B -->|HTTP response| F
    B -->|WebSocket events| F
    B <-->|SQL and notifications| P[("PostgreSQL")]
    F -.-> C["Shared core package"]
    B -.-> C
```

The frontend initiates WebSocket subscriptions. The event arrow shows the direction of application messages. Gameplay datagrams can take a separate path described in section 13.

## 3. Project structure

Each deployable Python package ships with its own copy of [core](../src/core). The diagram shows allowed dependency directions. Integration tests can import both applications.

```mermaid
flowchart TD
    I["Integration tests"] --> F["src/frontends"]
    I --> B["src/backends"]
    F --> FL["Frontend library"]
    B --> BL["Backend library"]
    F --> C["src/core"]
    B --> C
    FL --> C
    BL --> C
```

| Package | Responsibility | Entry point or reference |
| --- | --- | --- |
| Frontends | Listen, decode, translate and reply | [GameSpy launcher](../src/frontends/app.py) and platform launchers |
| Backends | Validate, authorize, transact and publish | [FastAPI application](../src/backends/routers/home.py) |
| Core | Shared models, configuration and protocol definitions | [Contracts](../src/core/contracts) and [settings](../src/core/settings.py) |
| Integration | Exercise both sides across the contract boundary | [Integration suites](../src/tests/integration) |

Use relative imports within a service, including its applications and
contracts. Import other services, shared libraries and Core by absolute
package name. Versioned protocols and individual Web Services modules
have separate boundaries. Run `python scripts/ci/import_style.py` from
the repository root to check static imports.

## 4. Frontend architecture

[ServicesFactory](../src/frontends/library/abstractions/server_launcher.py) coordinates lifecycle. Each concrete service binds a configuration name, client class and transport. For command-based protocols the [switcher](../src/frontends/library/abstractions/switcher.py) parses a frame and dispatches its commands in order.

```mermaid
flowchart TD
    S["ServiceBase"] --> N["Network service"]
    N --> C["Connection and ClientBase"]
    C --> W["SwitcherBase"]
    W --> H["CmdHandlerBase"]
    H -->|Local command| R["Build native response"]
    H -->|Business command| A["BackendClient"]
    A -->|Typed result| R
    R -->|Write to game| C
```

Some protocols retain session state in the frontend. The gateway path binds the peer and connection to a REST sender. It can route returned deliveries to other sockets in the same process group.

### Additional protocol listeners

Protocols live under `frontends/<family>/protocols/<module>`. Each leaf
owns abstractions, aggregates, applications and contracts following the
Presence Search Player layout. Its directory.py implements PSP searches
only. Shared Query Report and SOAP sockets belong to the parent service.
Server Browser has separate versioned listeners.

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

Each protocol launcher instantiates its own service classes. The
service client selects a switcher. Each handler declares its request,
result and response types. Stateful protocols inject a connection-bound
REST sender so one socket can carry several independently validated commands.
Medius channel state and codecs live in `frontends/sony_computer_entertainment/library/medius`.
Nintendo uses shared Pokémon codecs. The ranking host routes GTS and Plaza requests directly to their switchers.
Compose starts one container per protocol. Companion sockets share process-local routing.
For a standalone module use, for example,
`python -m frontends.electronic_arts.protocols.fesl.applications.server_launcher`.
This starts all listeners belonging to that module.

### Nintendo DWC

The [DWC launcher](dwc/README.md) uses the common service lifecycle and
the dwc protocol identifier. The frontend owns HTTP framing, socket peer
identity, request size limits and one-frame Global Terminal TCP connections.
Shared Pydantic models preserve binary requests and responses across the
private REST API. The backend dispatches to DWC handlers, each
with a single SQLAlchemy transaction. GameStats2 routes Pokémon requests
locally. NAS issues scoped grants through the partner authentication service.

## 5. Backend architecture

FastAPI validates the envelope before the router selects a handler. [HandlerBase](../src/backends/library/abstractions/handler_base.py) opens a transaction in `handle()`. The caller owns the transaction when it calls `handle_in_session()`.

```mermaid
flowchart TD
    A["FastAPI route"] --> B["Validate request envelope"]
    B --> C["Enter SQLAlchemy transaction"]
    C --> D["Check command and operate on data"]
    D --> E["Construct result and response"]
    E --> F["Commit and return"]
    D -->|Exception| G["Roll back"]
    E -->|Exception| G
    G --> H["Map error for frontend"]
```

### Backend protocol packages

The standard service layout under `src/backends/protocols/<family>` uses four modules.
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

## 6. Shared core and contracts

A shared type defines what crosses the REST boundary. The frontend adds parsing behavior. The backend validates the JSON payload against the shared type. The same arrangement applies to typed results and protocol errors.

```mermaid
flowchart LR
    F["Frontend parser"] -->|Extends| Q["Core request"]
    B["Backend envelope"] -->|Types data as| Q
    H["Backend handler"] -->|Creates| R["Core result"]
    W["Frontend encoder"] -->|Reads| R
```

See [base models](../src/core/contracts/base.py), [HTTP data](../src/core/contracts/http_data.py), [gateway models](../src/core/contracts/gateway.py) and the [frontend envelope builder](../src/frontends/library/network/envelope.py).

### Internal HTTP migration

Deploy the backend, frontends, service discovery clients and probes together.
Standard internal command routes accept POST envelopes with two top-level keys.
The frontend populates `info` with the listener UUID and socket peer. Service
tasks use the listener address and port. Business fields go inside `data`.
WebSocket connections carry real-time events. In UniSpyNet mode each connection requires a frontend JWT and an active listener lease. Individual services may require their own credentials.

```sh
curl -fsS http://127.0.0.1:8080/services -H 'Content-Type: application/json' \
  --data '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":{"online":true}}'
```

For /health, /health/live and /health/ready use an empty object for data.
For /services/register, /services/heartbeat and /services/unregister send
config and instance in data. For SAKE file transfers send metadata and a
URL-safe base64 payload in data. Download responses remain binary.

## 7. Network architecture

### Shared network library

Import generic TCP, UDP, HTTP and WebSocket support from `frontends.library`.
Use ServerParams to set worker limits and shutdown grace. Supply a connection
subclass for framing or a socket handler for a raw transport. Each protocol
keeps its parser, message boundaries and error mapping. The GameSpy imports
remain available as adapters. The common library cannot import a protocol.

The class hierarchy below covers the shared transports. Protocol adapters may specialize the handler class or supply connection-specific framing.

```mermaid
classDiagram
    NetworkServiceBase <|-- TcpService
    NetworkServiceBase <|-- UdpService
    NetworkServiceBase <|-- HttpService
    TcpService <|-- SSLService
    HttpService <|-- HttpsService
    TcpService ..> TlsAcceptor : optional
    HttpService ..> TlsAcceptor : optional
```

| Transport | Examples | Implementation |
| --- | --- | --- |
| TCP or TLS over TCP | GameSpy Chat, EA FESL, BlazeRedirector, Sony NP | [TCP](../src/frontends/library/network/tcp_handler.py) · [Gateway listeners](../src/frontends/library/network/listener.py) |
| UDP | Query Report, NATNEG, NPUDP | [UDP](../src/frontends/library/network/udp_handler.py) |
| HTTP or HTTPS | GameSpy WebServices | [HTTP](../src/frontends/library/network/http_handler.py) |
| WebSocket client | Backend event subscriptions | [WebSocket](../src/frontends/library/network/websocket.py) |

## 8. Protocol processing

Follow a successful GameSpy PeerChat `NICK` command from a connected player. The [frontend handler](../src/frontends/gamespy/protocols/chat/applications/handlers.py) checks the command before the [Chat router](../src/backends/routers/gamespy/chat.py) invokes the [backend handler](../src/backends/protocols/gamespy/chat/handlers.py).

```mermaid
sequenceDiagram
    participant G as Game
    participant F as Chat frontend
    participant B as Chat backend
    participant D as PostgreSQL
    G->>F: NICK player
    F->>F: Parse IRC line into NickRequest
    F->>B: POST NickHandler with info and data
    B->>D: Resolve user and update nickname
    D-->>B: Flush succeeds
    B->>B: Build NickResult and commit
    B-->>F: Return result with nick_name
    F->>F: Update local nickname and build NickResponse
    F-->>G: Welcome line
```

Two branches change this path. An unauthenticated `NICK *` fails the local login check before any HTTP request. For an authenticated `NICK *`, the backend checks for a usable existing nickname. The frontend renders protocol errors in the game's format. The [backend client](../src/frontends/library/network/backend_client.py) avoids replaying potentially mutating POSTs after a transport failure.

## 9. Request, result and response

The word *response* refers to two different objects. The backend response carries structured data. The frontend response builds the bytes or text accepted by the game.

```mermaid
classDiagram
    CoreNickRequest <|-- FrontendNickRequest
    BackendNickRequest --> CoreNickRequest : data
    BackendNickResponse --> NickResult : result
    FrontendNickResponse --> NickResult : _result
    class FrontendNickRequest {
        gs_parse()
    }
    class NickResult {
        str nick_name
    }
    class FrontendNickResponse {
        build()
        sending_buffer
    }
```

The diagram prefixes same-named classes with their layer for clarity. In code, trace [frontend NickRequest](../src/frontends/gamespy/protocols/chat/contracts/requests.py), [core NickRequest](../src/core/contracts/chat/requests.py), [backend NickRequest](../src/backends/protocols/gamespy/chat/requests.py), [NickResult](../src/core/contracts/chat/results.py) and the [wire response](../src/frontends/gamespy/protocols/chat/contracts/responses.py). Legacy requests may retain an empty raw field or HTTP metadata. Keep binary payloads separate from routing fields.

## 10. Service lifecycle

The [launcher](../src/frontends/library/abstractions/server_launcher.py) prepares bound sockets before starting the serving loops. The [registry](../src/backends/services/register.py) uses a PostgreSQL transaction lock to serialize competing claims for a UUID, including the first registration when no row exists.

ServiceBase uses the configured server_id unchanged for registration,
heartbeat, shutdown, protocol requests and routed WebSockets. Assign each
concurrently running listener a distinct UUID, including copies on different
devices. Local mode uses a per-listener launch UUID. In UniSpyNet mode all listeners started in a single process share a signed instance UUID. The registry derives a private lease owner UUID from the registered frontend, instance, account and session so that another user cannot claim ownership by copying an instance ID.

```mermaid
flowchart TD
    A["Read configured UUID and bind socket"] --> B["POST register"]
    B -->|Online UUID| C["409 and stop startup"]
    B -->|Accepted| D["Registered"]
    B -->|Temporary network failure| E["Log and schedule retry"]
    D --> F["Start serving and subscribe as needed"]
    E --> F
    F --> G{"Next lifecycle action"}
    G -->|Every 30 seconds| H["Renew or retry registration"]
    H -->|Success| G
    H -->|Registration conflict| C
    H -->|Heartbeat error| I["Log and retry on next tick"]
    I --> G
    G -->|Shutdown| J["Unregister owned lease"]
```

| Identifier | Source | Scope |
| --- | --- | --- |
| `server_id` | Listener configuration | Stable registration and routing address |
| `instance` | Per-service in local mode or per-process in UniSpyNet mode | Lease owner for renewals and shutdown |
| Connection ID | Frontend gateway | Live socket in its routing group |
| User ID / profile ID | Backend account records | Account and game identity |

A duplicate online UUID returns HTTP 409 even across protocol and service names. A startup conflict unwinds the group and unregisters its successful claims. Local mode retries a transient registration failure. An authenticated startup fails if it cannot register every selected listener. A rejected heartbeat does not automatically replace an owner.

The registry reports a lease offline after 90 seconds without renewal. Explicit shutdown releases it immediately. Once another instance claims the UUID, the old instance cannot renew or revoke the new lease. Historical rows remain available for discovery.

Use POST /services with optional protocol, name, server_id and online filters.
Keep discovery and backend REST on a trusted network. The unused public
/token placeholder has been removed. Per-protocol provider identities use
[signed partner authentication](partner-auth.md). See [listener TLS](tls.md).

## 11. Database architecture

The backend uses one PostgreSQL database with multiple schemas. The diagram groups schemas by purpose. The boxes within PostgreSQL name actual schemas.

```mermaid
flowchart TD
    H["Backend handlers and services"] --> S["SQLAlchemy session"]
    S --> P[("PostgreSQL")]
    P --> C["common"]
    P --> G["gamespy"]
    P --> E["ea, sce, dwc"]
    P --> A["activision, bioware, team17, public_api"]
```

| Storage | Examples |
| --- | --- |
| `common` | Frontend registrations, broker events, partner authentication and shared chat views |
| `gamespy` | Accounts, profiles, game state and GameSpy-specific sessions |
| Platform schemas | Platform-specific persistence with shared services where required |

[Engine setup](../src/backends/library/database/engine.py) owns connection pooling. [Database models](../src/backends/library/database) map tables. [Startup migration](../src/backends/library/database/migrate.py) runs on the backend. See [database migrations](database-migrations.md) before changing an existing installation.

## 12. Events and notifications

A command has a direct HTTP reply. Other connected players can receive events independently. The diagram traces a cross-worker Chat delivery. A notification carries the event ID, while the stored row carries the body.

```mermaid
sequenceDiagram
    participant A as Sender frontend
    participant B as Backend writer
    participant P as PostgreSQL
    participant W as Subscriber worker
    participant F as Recipient frontend
    A->>B: POST chat command
    B->>P: Store broker event and notify in transaction
    B->>P: Commit
    P-->>W: NOTIFY event UUID
    W->>P: Read event by UUID
    P-->>W: Event body
    W-->>F: WebSocket delivery
    F->>F: Deliver to matching local sessions
```

### PostgreSQL notifications

Chat and Query Report each use a dedicated LISTEN connection per backend
worker. Each authenticated BFMC subscription uses one more. Use direct
connections or session pooling. Budget these in addition to the SQLAlchemy
pool. A notification carries a UUID, so large messages and repeated messages
in one transaction work without exposing the body to every database listener.
Workers read the body from common.broker_events. Events expire after five
minutes and subsequent writes prune expired rows in batches. Delivery is
best effort. Listeners reconnect but do not replay missed notifications.

Subscriptions carry server events. Send commands and heartbeats over HTTP. A client application message on an event-only subscription closes it with code 1008. See the [Chat router](../src/backends/routers/gamespy/chat.py) and [Query Report router](../src/backends/routers/gamespy/query_report.py).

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

## 13. NAT traversal and QUIC relay

GameSpy NATNEG coordinates peer negotiation. In the optional QUIC deployment each player runs an adapter that accepts the game's UDP packets. The relay forwards negotiation packets to NATNEG. Authorized peers can switch to a direct path.

```mermaid
flowchart TD
    A["Game A"] <-->|Local UDP| L["Player adapter A"]
    B["Game B"] <-->|Local UDP| R["Player adapter B"]
    L <-->|QUIC| Q["QUIC relay"]
    R <-->|QUIC| Q
    Q <-->|Negotiation over UDP| N["NATNEG listener"]
    N <-->|Business commands| API["Backend API"]
    L <-->|Authorized direct QUIC| R
```

The two gameplay paths are alternatives. Relayed gameplay passes through the relay. Direct gameplay runs between adapters. Neither requires an HTTP request per game datagram. The [QUIC guide](quic-relay.md) covers player keys, UDP ports, path selection and troubleshooting. The [NATNEG session relay](publishers/urs.md) also supports local UDP forwarding after allocation.

## 14. SSL and encryption

TLS runs inside the bounded HTTP or TCP worker. The shared [TlsAcceptor](../src/frontends/library/network/tls/acceptor.py) selects the handshake before giving the stream to the application handler. The same listener identity serves modern and explicitly enabled legacy clients.

```mermaid
flowchart TD
    A["Accepted TCP connection"] --> B{"TLS enabled?"}
    B -->|No| C["Plain stream"]
    B -->|Yes| D{"Legacy compatibility enabled?"}
    D -->|No| M["Modern TLS"]
    D -->|Yes| E{"Inspect ClientHello"}
    E -->|Modern| M
    E -->|Supported legacy format| L["Legacy handshake"]
    M -->|Success| H["HTTP or TCP handler"]
    L -->|Success| H
    C --> H
    M -->|Failure| X["Close connection"]
    L -->|Failure| X
```

| Listener | Policy |
| --- | --- |
| WebServices | HTTP by default, optional direct HTTPS |
| FESL and FESLServer | Configurable TLS on TCP |
| BlazeRedirector | TLS required |
| NP | Modern TLS only. NPUDP remains UDP. |

The [embedded identity](../src/frontends/library/network/tls/identity.py) is distributed with the frontend. Treat it as public. A failed handshake closes the connection without falling back to plaintext. See [TLS settings](tls.md) for legacy opt-in. GameSpy Web Auth certificates remain separate.

## 15. Authentication architecture

### Current game authentication

Each platform retains its game login format. For GameSpy Web Auth the [frontend Web Auth code](../src/frontends/gamespy/protocols/web_services/modules/auth/abstractions/contracts.py) reads the configured RSA key for password decryption and login certificate signing. The [backend login handlers](../src/backends/protocols/gamespy/web_services/handlers.py) check credentials and issue sessions. Services that accept SDK certificate proofs use the [frontend verifier](../src/frontends/verification/certificate.py) and forward the verified identity for [backend authorization](../src/backends/protocols/gamespy/certificate.py). These responsibilities are unchanged by listener TLS simplification.

```mermaid
sequenceDiagram
    participant G as GameSpy SDK
    participant F as WebServices frontend
    participant B as Backend
    G->>F: LoginProfile SOAP request
    F->>F: Parse and prepare credential digest
    F->>B: Login request over HTTP
    alt Valid profile
        B-->>F: Profile and session token
        F->>F: Create peer key and sign login certificate
        F-->>G: SOAP certificate and session header
    else Invalid credentials
        B-->>F: Login error
        F-->>G: SOAP denial
    end
```

[Partner authentication](partner-auth.md) handles trusted issuers and scoped grants. Game credentials, relay keys, provider signatures and service UUIDs are separate from UniSpyNet login.

### UniSpyNet login

See [authentication settings](configuration.md#authenticated-frontend-transport). The backend verifies the frontend JWT against the configured issuer and checks the game account against its subject.

```mermaid
sequenceDiagram
    participant C as UniSpyClient
    participant N as UniSpyNet
    participant F as Frontend
    participant B as Backend
    C->>N: Authenticate account
    N-->>C: Account session
    opt First launch for this issuer and account
        C->>N: Register frontend
        N-->>C: Persistent frontend UUID
    end
    C->>N: Request token for frontend UUID and launch UUID
    N-->>C: Signed frontend JWT
    C->>F: Pass JWT and UUID through stdin
    F->>B: Register over verified HTTPS
    B->>N: Fetch public signing keys on cache miss
    B->>B: Verify grant and claim listener lease
    F->>B: Send commands and open WSS subscriptions
    loop Before expiry
        C->>N: Renew grant for same instance
        C->>F: Replace token through stdin
        F->>B: Reconnect WSS and renew lease
    end
    C->>F: Close stdin on stop
    F->>B: Unregister each listener
```

## 16. Deployment architecture

**Current deployment options.** Compose can group protocol containers on a server. The optional QUIC player adapter runs on the user's device. A developer can also run frontend modules locally. The [Compose guide](protocols-compose.md) describes profiles and port ownership.

```mermaid
flowchart TD
    subgraph Device["Player device"]
        G["Game"] --> A["Optional QUIC adapter"]
    end
    subgraph Host["Server deployment"]
        R["QUIC relay"] --> N["NATNEG"]
        F["Protocol containers"] <-->|HTTP and WS| B["Backend"]
        N -->|HTTP| B
        B --> P[("PostgreSQL")]
    end
    G <-->|Native game traffic| F
    A <-->|QUIC| R
```

**Authenticated desktop deployment.** Run the protocol adapter beside the game.

```mermaid
flowchart TD
    subgraph Device["Player device"]
        G["Game"] <-->|Native protocol| F["UniSpy frontend"]
        T["Trusted certificate file"] --> F
    end
    subgraph Server["Managed services"]
        B["Backend"] --> P[("PostgreSQL")]
    end
    F <-->|HTTPS and WSS| B
```

Local REST and WS carry sensitive data over plaintext connections. Keep them on a trusted network. Exclude request and response bodies from logs. Do not send UniSpyNet credentials or JWTs over those connections. Authenticated mode changes neither [listener defaults](../common/config) nor current routing.

## 17. Adding a protocol

Use [Presence Search Player](../src/frontends/gamespy/protocols/presence_search_player) as a reference for a conventional command. Follow `Check` for a single result and `Nicks` for a collection. Review the [repository conventions](../AGENTS.md) first.

```mermaid
flowchart TD
    A["Capture success and error fixtures"] --> B["Define shared types"]
    B --> F["Implement parser and wire response"]
    B --> H["Implement router, handler and data access"]
    F --> T["Round-trip test"]
    H --> T
    T --> L["Check listener configuration and deployment"]
    L --> CI["Run boundary checks and protocol suites"]
```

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

## 18. Testing architecture

```mermaid
flowchart TD
    F["Frontend tests"] --> P["Packet parsing and native replies"]
    B["Backend tests"] --> D["Validation, transactions and storage"]
    I["Integration tests"] --> X["Frontend to backend round trips"]
    P --> C["CI coverage and checks"]
    D --> C
    X --> C
    C --> L["Live SDK and deployment checks"]
```

### Imports and test layout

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

### Checks

Run `python scripts/ci/architecture.py` from the repository root. The check
includes function-local imports and literal dynamic imports. Integration
tests may import both services. Live CI jobs expose only one service and
core to each Python process via separate search paths. See [CI](ci-cd.md)
for disposable service requirements.

For the registration changes, run the [registry tests](../src/backends/tests/common/registry/service_registry_tests.py) and [two-listener integration test](../src/tests/integration/common/frontend_registration_tests.py) with disposable PostgreSQL. Verify that only one concurrent claim succeeds and the losing instance cannot revoke the winner. The [transport tests](../src/frontends/tests/library/network/tls_tests.py) cover HTTPS, secure TCP, plaintext rejection and legacy handshakes.
