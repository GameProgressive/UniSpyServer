# UniSpy protocol contracts

Use the section for the layer being edited. Frontend requests parse wire input.
Backend requests wrap the shared contract in `data`. Only the frontend uses
`_response` and `sending_buffer`. The backend uses `response`.

## Protocol ownership across services

Core protocol modules define shared data contracts, operation names, bounds
and enums only. Never put packet inspection in a property, validator, SQL
query or database default. Decode once on the player's device. Return typed
business results and events, then build the game reply in that same Frontend.
Keep binary assets opaque in storage and use explicit fields for searchable
metadata. Do not expose account credentials in listings or notifications.

This applies to NP tickets, Medius records, SVO pages, EA frames, Nintendo
forms, rankings, trades and downloads, GameSpy reports, catalog manifests,
legacy text, identifiers and checksums. Platform authorization, ownership,
quotas, transactions and business event pushes remain on Backend. Never use
event delivery to request protocol work from a device. Do not forward game
challenges or proofs to the platform verification API.

Update both ends of a contract together. Keep fresh module schemas in
common/database and test fixtures in common/data. Do not add migrations.

## Message forwarding across Frontends

Use the existing GameSpy Chat channel broadcast flow as the reference for
all protocols that forward messages between players. Keep Chat's current
`MessageBroadcast` endpoint, broker, WebSocket delivery and sender exclusion
behavior. The sending Frontend builds the message locally and submits its
`sending_buffer` with routing metadata. The receiving Frontend handles local
recipient selection, connection-specific encryption and socket delivery.

A forwarded payload may contain arbitrary text or binary data supported by
the transport, including a complete game protocol message. Backend may
carry it unchanged through the broker and WebSocket. Backend checks sender
authorization, membership, destinations and size limits using the envelope.
It must never parse, construct, rewrite or execute the game payload. Keep
transport serialization lossless and separate from game protocol encoding.

Preserve existing business event pushes. Forwarding an opaque game message
does not require converting it to a structured business event, adding a
generic messaging API or invoking a Frontend handler from Backend. Core
contains only the shared forwarding contracts.

## Frontend deployment and trust boundaries

- Parse Server Browser and SAKE filters, ATLAS paging, and indexed game statistics on the device. Send typed conditions, ranges and participant records. Backend authorizes owners and executes bounded queries and scoring rules.
- Return observed NAT endpoints and relay eligibility to the requesting Frontend. Select the NAT strategy locally. Keep framing, game error codes, SDK field order, and HTTP response formatting in Frontend.
- Store ATLAS snapshots as structured JSONB with a separate digest. Never reconstruct a binary report envelope on Backend.

- Resolve game download paths, conditional responses, packet budgets and per-entry sizes in the existing Frontend. Persist normalized values and enforce business quotas in Backend. Keep Core limited to shared contracts.
- Build the separate frontend and backend image targets. Preserve Chat and QR opaque message forwarding without interpreting the payload or calling Frontend from Backend.

All game protocol calculations run on the player's device in the existing
Frontend. This includes wire decoding and encoding, challenge/response, login
proofs, certificate validation, friend request signatures, product keys,
statistics proofs, password derivation, file hashes and legacy report checks.
Keep protocol algorithms out of shared contracts. Fixed public compatibility
material belongs on the device. Preserve fresh password salts and service tokens.

Backend must never import, invoke or package Frontend code, directly or
indirectly. Do not add verification workers, callbacks, IPC, dynamic imports,
SQL expressions or architecture exceptions to move protocol work to the host.
Test each role with only its own package and core. Frontend offline tools
prepare FESL and Medius credentials, CDKey and Arcade digests and ATLAS records.
Pass only the prepared material to the backend. Never provision a player device
from a database dump of stored login or product secrets.

Generate Theater EKEY/SECRET, game session keys, tickets and handoff tokens
in the existing Frontend. Validate SVO signatures and pad cookies there.
Compute Pokémon GSIDs, Mii CRCs and Tony Hawk MOTD and upload checksums on
the device. Catalog storage holds source data only. Backend binds opaque
values to authorized owners and manages lifetime and uniqueness.

Backend must never initiate HTTP calls to Frontend Relay. Keep business
event pushes, membership checks, lease management and authorization.
Frontend selects local or configured URS allocation, builds NATNEG and Chat
requests and consumes the results. Never forward control credentials from
Backend or distribute them in ordinary player builds.

Local deployments assume trusted frontends on player devices. Perform all
game password validation, format conversion, challenge generation and response
verification in that existing Frontend. Only the device opens encrypted account
grants. Registration creates a random grant and a password-encrypted copy.
Store both in one transaction. Read-only lookup may return only the encrypted
copy. Never send game passwords, password digests or expected proofs to the
backend. Never return the stored grant or accept a success flag. The final
transaction binds the presented grant to the requested account or resource.
Only the existing UniSpyNet flow may forward its platform credentials.
Do not retry a mutation or log credential payloads.

Keep pending game proofs on the device. The backend may store and atomically
consume opaque lease IDs, including on failed attempts. Keep issuer authority,
expiry, quotas and access control in the backend. The backend must not parse
game password formats or generate game challenges, even in offline tools.

The backend owns business decisions, authorization, quotas, database writes,
one-use challenge consumption, expiry and session state. Keep game algorithms
out of handlers, storage helpers and SQL. Frontends generate logical file IDs,
ETags and HTTP conditional responses. Backends store and retrieve these values.
Retain service authentication, partner trust and relay authorization on
the server. Keep access checks in place. Do not
turn a game compatibility proof into a service authentication credential.

Read each listener's server_id from configuration and use it unchanged.
The backend must reject duplicate online UUIDs across protocols and service
names with HTTP 409. A per-launch instance UUID tracks lease ownership only.

Keep local deployments on the existing HTTP and WS defaults without JWTs.
In unispynet mode, require HTTPS and WSS between the frontend and backend.
Verify the backend certificate and hostname before sending a token. Never send
UniSpyNet account or Backend credentials over that link. UniSpyNet issues the frontend JWT.
UniSpyClient passes it through a private pipe and rotates it for the same
runtime instance. Validate the signature, issuer, audience, scope, expiry,
instance and lease ownership on the backend. Keep signing keys on UniSpyNet
and the TLS private key on the backend. Never log credentials or tokens.

GameSpy Web Auth is independent of transport TLS. Keep game-facing certificate
handling in frontend adapters. Preserve the binding between a verified login,
its profile, title and session when changing legacy implementations. Never
replace an authentication decision with a client-supplied success flag.
Do not introduce new UniSpyNet JWT or random-code flows during this refactor.

## Frontend protocol contracts

Apply these rules to every new or modified frontend protocol command under
`src/frontends/` and its shared contracts in `src/core/contracts/`. This includes
ports from other languages. Follow the GameSpy `presence_search_player` pattern
even when neighboring code still uses a different design.

### Read before editing

Trace the Check command through these files. Use Nicks for collection results.
Paths are relative to the repository root.

- [Shared requests](src/core/contracts/presence_search_player/requests.py)
- [Shared results](src/core/contracts/presence_search_player/results.py)
- [Protocol bases](src/frontends/gamespy/protocols/presence_search_player/abstractions/contracts.py)
- [Requests](src/frontends/gamespy/protocols/presence_search_player/contracts/requests.py)
- [Results](src/frontends/gamespy/protocols/presence_search_player/contracts/results.py)
- [Responses](src/frontends/gamespy/protocols/presence_search_player/contracts/responses.py)
- [Switcher](src/frontends/gamespy/protocols/presence_search_player/applications/switcher.py)
- [Handlers](src/frontends/gamespy/protocols/presence_search_player/applications/handlers.py)

### Request

- Define typed fields in the shared request contract. Import the protocol's
  shared requests module as `fnt` in frontend `contracts/requests.py`.
- Declare each concrete command as `class XxxRequest(fnt.XxxRequest, RequestBase)`.
  Use the local protocol base. Keep common decoding in that base or shared helpers.
- Implement an explicit `@staticmethod` named `gs_parse` on every concrete request.
  Annotate `raw_request` with the actual protocol input type and return
  `"XxxRequest"`. Follow this sequence from CheckRequest.

  ```python
  class XxxRequest(fnt.XxxRequest, RequestBase):
      @staticmethod
      def gs_parse(raw_request: str) -> "XxxRequest":
          data = RequestBase.gs_parse(raw_request)
          data_dict = data.model_dump()
          # Map command-specific fields here.
          data = XxxRequest(**data_dict)
          return data
  ```

- Preserve the protocol's keys, defaults, validation and encoding. Decode each
  layer once. Avoid model wrappers, generic classmethod factories and inheritance
  from another protocol's concrete request.

### GameSpy SOAP requests

- Decode each SOAP envelope once in the Frontend. The WebServices switcher
  queues the decoded SoapAction with its command name. Concrete gs_parse
  methods reuse that action. Accept raw HttpData only for direct parser calls.
- During debugging, frontend.json sets forward_raw_request to true by default.
  Set it to false and restart the Frontend before public or production use.
  The flag applies to WebServices and the dedicated Direct2Game and Brigades
  SOAP endpoints. It does not enable logging or change non-SOAP protocols.
- With forwarding enabled, include data.debug_request with raw_request,
  command_name and a snapshot of request_dict taken before field extraction.
  Preserve the HTTP method, path, query, headers and body. Include DIME bytes
  as dime_base64. Failed decoding can leave the action and dictionary empty.
  Capture only requests sent to Backend, never create a separate debug POST.
- With forwarding disabled, omit debug_request and original headers, query
  and body from SOAP uploads. Keep typed business credentials and required
  routing metadata. Internal non-SOAP routes keep their own authentication.
- Treat diagnostic data as sensitive and untrusted. Never use it for Backend
  authentication, dispatch or game logic. Do not log, persist or echo it.
  Keep each snapshot on its own request. Responses can consult the local
  request and result without a round trip for the original fields.
- Keep ATLAS DIME attachments separate from the decoded action. Validate and
  convert report bytes in the Frontend before forwarding business data.
- Route CatalogService.svc, AccountService.svc and PurchaseService.svc to
  the dedicated Direct2Game client. Preserve its endpoint and SOAPAction
  checks. Only legacy Direct2Game and CommerceService ASMX aliases use the
  WebServices Direct2Game switcher.

### Result

- Use neutral payload names such as `GatewayPayload` and `NintendoHttpPayload`
  for fields common to backend results and transport responses. Derive concrete
  protocol results from the shared result base even when they add no fields.
  Do not alias a Response to a Result, alias a Result to a Response, or make a
  Result inherit a transport Response. Both sides must import the same concrete
  result. Keep the protocol's response builder in its own responses.py.

- Define `XxxResult(ResultBase)` once in shared `contracts/<protocol>/results.py`
  under `src/core/`. Use typed fields and explicit Pydantic models for nested
  records, as in `NickResultData` and `NicksResult`.
- In frontend `contracts/results.py`, explicitly re-export the shared classes
  with same-name aliases, including nested record types. Follow this example.

  ```python
  from core.contracts.presence_search_player.results import CheckResult as CheckResult
  ```

- Keep the same class identity across frontend and backend. Do not duplicate,
  subclass or wrap results in the frontend. Keep wire formatting in Response.

### Response

- In frontend `contracts/responses.py`, follow `CheckResponse` for each reply.
  Import the result from local `.results`. Use this class structure.

  ```python
  class XxxResponse(ResponseBase):
      _result: XxxResult

      def __init__(self, result: XxxResult) -> None:
          assert isinstance(result, XxxResult)
          super().__init__(result)

      def build(self):
          self.sending_buffer = ...  # Replace with the encoded reply.
  ```

- Build the reply from typed `self._result` fields. Set `self.sending_buffer`
  on every reply path. Preserve the actual protocol's buffer type, field order,
  framing, error responses and empty results. Keep transport sends and business
  logic outside `build()`. Preserve one-way commands without inventing replies.

### Handler placement

- Define all concrete frontend command handlers in the owning protocol's
  `applications/handlers.py`, including local commands and handlers for
  individual features. Import them from that module in switchers and tests.
- Keep reusable handler bases in `abstractions/handler.py`. Connection state,
  codecs, socket adapters and switchers retain their existing responsibilities.
  A nested protocol or protocol version owns its own handlers.py.

### Integration and verification

- Dispatch through `XxxRequest.gs_parse(raw_request)` in the switcher. Follow
  `CheckHandler` for concrete class annotations on `_request`, `_result` and
  `_response` for request/reply commands. Read typed request fields directly.
  Keep wire-field extraction out of handlers.
- When migrating a wrapper, update its consumers together. Preserve genuine
  contract fields named `data`, such as `NicksResult.data`.
- Add or update tests for concrete parsed types and mapped values, shared result
  identity, dispatch and exact encoded replies. Cover relevant error and empty
  cases. Run affected tests and type checks. Report any checks that could not run.

## Backend protocol contracts and database access

Apply these rules to new and modified code under `src/backends/` and the
corresponding shared models in `src/core/contracts/`. Follow the Check command
in GameSpy `presence_search_player` when adding a protocol or porting a command.
Older commands in the same module can deviate from these rules.

### Read before editing

- [Router](src/backends/routers/gamespy/presence_search_player.py)
- [Request envelopes](src/backends/protocols/gamespy/presence_search_player/requests.py)
- [CheckHandler](src/backends/protocols/gamespy/presence_search_player/handlers.py)
- [ORM functions](src/backends/protocols/gamespy/presence_search_player/data.py)
- [Shared results](src/core/contracts/presence_search_player/results.py)
- [Response envelopes](src/backends/protocols/gamespy/presence_search_player/responses.py)
- [Transaction and response lifecycle](src/backends/library/abstractions/handler_base.py)
- [Backend base contracts](src/backends/library/abstractions/contracts.py)

### Request, result and response

- In protocol `requests.py`, import shared request definitions as `fnt`. Derive
  the protocol request base from the backend library request base. Declare
  `data: fnt.XxxRequest` on the concrete envelope. Keep client metadata in
  `info`. Read command fields through `self._request.data`.
- Define each result and its nested records once in Core. Import the same
  types in the backend handler and response. Keep protocol parsing, wire
  encoding, database sessions and ORM entities out of the shared contracts.
- In `responses.py`, derive data responses from `DataResponse` and declare
  `result: XxxResult`. For acknowledgement-only commands preserve the
  `OKResponse` contract and leave the handler result unset.
- Keep routers thin. Accept a typed request, instantiate the matching handler,
  call `handler.handle()` and return `handler.response` with its concrete
  return annotation. Keep database access and business decisions in the
  handler and data layers.

### Backend Request and Response review

Audit both envelopes for every command, including commands outside the usual
file names, common services and routes registered by `register_commands()`.
Use the actual imported classes and inherited fields when reviewing aliases.
A matching class name alone does not establish compatibility.

```python
# requests.py
import backends.library.abstractions.contracts as lib
import core.contracts.presence_search_player.requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase


class CheckRequest(RequestBase):
    data: fnt.CheckRequest
```

```python
# responses.py
from backends.library.abstractions.contracts import DataResponse
from core.contracts.presence_search_player.results import CheckResult


class CheckResponse(DataResponse):
    result: CheckResult
```

- Keep concrete envelopes in the protocol's `requests.py` and `responses.py`.
  Put handlers in `handlers.py`. Check spelling and capitalization across
  imports, especially Request, Response and Result suffixes. Preserve existing
  endpoint paths and external aliases during renames.
- Verify the router parameter and the handler's `_request` refer to the same
  backend request. Resolve `data` to the specific shared input accepted by
  the backend. Preserve typed intermediate bases, envelope validation and
  the separation of trusted `info` from client payloads. Check protocol
  adapters against the actual serialized payload.
- Verify that the handler's `_result`, the object it constructs and the
  response's `result` agree. Define shared payloads in Core. Keep outbound
  formatting, database operations and handler execution out of envelopes.
- Verify the handler's `response` and the route's return annotation or
  explicit FastAPI response model agree. Declare all valid alternatives for
  conditional acknowledgements. For an endpoint that unwraps a payload or
  streams a file, verify its public return type separately from its internal
  envelope. Avoid changing its wire format to satisfy a naming convention.
- Exercise a valid request, invalid or missing fields, response serialization
  and the relevant acknowledgement or error paths. Check the registered
  route's request and response models as well as the Python annotations.

### Handler lifecycle

For a command returning data, declare all three attributes directly on the
concrete handler. The handler stores `_result`. The response envelope exposes
`result`. The base class reads the concrete class's `response` annotation at
runtime, so it must resolve to the response class.

```python
class ValidHandler(HandlerBase):
    _request: ValidRequest
    _result: ValidResult
    response: ValidResponse

    def _data_operate(self) -> None:
        self._is_exist = data.is_email_exist(self._request.data.email, self._session)

    def _result_construct(self) -> None:
        self._result = ValidResult(is_account_valid=self._is_exist)
```

- Use `_request_check()` for request and authorization checks,
  `_data_operate()` for business decisions and calls to data functions, and
  `_result_construct()` for building typed shared results. Preserve the
  protocol's error mapping. Let `HandlerBase._response_construct()` wrap the
  result. Never override this final method.
- For an acknowledgement, declare the concrete request, `_result: None` and
  the appropriate OK response. Keep one-way behavior intact.
- Keep shared algorithms in services. Pass the current session to collaborating
  services and use `handle_in_session(session)` for nested handler operations
  that belong to the same transaction.

### ORM and session ownership

- The handler layer owns the transaction. Reuse the existing
  `HandlerBase.handle()` scope with `Session(engine)` and `session.begin()`.
  It commits on success and rolls back on exceptions. Propagate failures so
  incomplete changes cannot be committed.
- Put protocol queries and mutations in `data.py`. Use dedicated shared data
  modules for persistence reused by multiple protocols. Pass a required typed
  `session: Session` argument explicitly. Prefer the final argument for new
  functions, following `verify_email`. Keep existing public call signatures
  compatible when migrating code.
- Data functions must never open a connection, create a session, start or end
  the caller's transaction, or call `commit()`, `rollback()` or `close()`.
  Use `session.flush()` when generated keys or pending changes are needed.
- Use mapped SQLAlchemy models and attributes for every business query and
  write. Follow the reference's `session.query(Model).where(...)` style.
  ORM `select(Model)`, `session.get()`, `session.add()`, `session.delete()`
  and mapped ORM statements passed to `session.execute()` are valid.
  Preserve bound values, locking, conflict handling and transaction semantics.
- Do not use raw SQL strings, interpolated SQL, `text()`, `literal_column()`,
  driver SQL or cursors for business data. Schema definitions, model DDL and
  PostgreSQL broker control commands such as `LISTEN` belong in their
  infrastructure modules. Never use those paths to bypass the ORM.
- Standalone jobs and startup checks own their scope at their outer entry
  point and pass a session into data functions. Keep schema changes separate
  from contract refactoring. Maintain the current PostgreSQL schema directly
  in `common/database/<service>.sql`. Use `electronic_art.sql` for the ea schema.
  Keep cross-service foreign keys in `relationships.sql` and include service files
  in dependency order from `common/init.sql`. Do not add incremental migrations,
  schema history, upgrade scripts or startup DDL. Maintain default data directly
  in the corresponding service SQL file, including the GameSpy catalog.
  Keep only disposable test fixtures in `common/data/<service>.py` and
  register their loaders in `common/data/__main__.py`. Never generate
  service SQL from Python. Exclude fixtures from release packages.
  Use `python common/data --test-data` only for disposable databases.

```python
def verify_email(email: str, session: Session) -> bool:
    count = session.query(Users).where(Users.email == email).count()
    return count == 1
```

### Backend verification

- Test the request envelope, concrete handler annotations, shared result type,
  response payload or acknowledgement, and error cases. For writes, verify
  commit and rollback using an isolated test database. Verify composed
  operations share the same session.
- Run affected backend and integration suites, plus frontend contract tests
  when shared types change. Run `python scripts/ci/architecture.py`,
  `python scripts/ci/import_style.py` and the repository's type and formatting
  checks. Report skipped checks and any remaining deviations.

## Frontend listener definitions

- Follow `src/frontends/gamespy/protocols/presence_search_player/applications/server_launcher.py`. Define one concrete service class for each fixed listener. Pass `config_name`, `client_cls` and `network_server_cls` explicitly to the base constructor.
- Use the appropriate ServiceBase directly. Keep transport-specific setup in the shared gateway or Nintendo ServiceBase. Do not duplicate constructor bindings as `protocol_client` or `listeners` class attributes or annotations. Verify the arguments passed to the base constructor in tests.
- Put the listener in `common/config/<module>.json` under `servers` using the four fields in `gamespy.json`. Keep fixed listening ports out of shared protocol contracts and deployment profiles. Keep public endpoints advertised to clients separate from local binds.
- Instantiate local service classes in each protocol's own `applications/server_launcher.py`. Use a guarded `__main__` entry point, `DebugHelper` and `ServicesFactory`. For multi-listener protocols use a local `services()` factory, share peer routing within the protocol and release partially constructed listeners on failure.
- Keep reusable transport in `frontends/library`. Production startup must not resolve class names through a registry or depend on test fixtures.
- Deploy one Compose file per platform and one container per protocol. Run each Python entry point directly. Different platform hosts can publish the same port. Validate conflicts within each host and keep administrative ports private.
- Update Compose mounts and published ports, offline packaging, CI fixtures and listener tests together. Check TCP and UDP bindings separately, including cleanup when a later bind fails.

## Service package names

Use full snake_case platform and service names consistently across frontends,
backend protocols and routers, shared contracts, tests, and listener config files.
For example, use `electronic_arts`, `sony_computer_entertainment`, and
`nintendo_wifi_connection`. Keep established protocol names when their expansion
is uncertain. Keep the existing package hierarchy.

Keep wire IDs, registration names, URLs, database schema names, credentials,
environment variable prefixes and deployment IDs stable. Use
`src/core/service_names.py` when translating those IDs to package names.
GameSpy's `quic_relay` is distinct from the shared relay service.


## Deployment and player identity

- Select authentication.mode on the Backend. Never downgrade on failure. A local Backend persists its own ID and assigns each Frontend its ID, opaque access token and rotating renewal credential. Require the token and listener ownership after enrollment. Local mode contacts no platform.
- UniSpyNet assigns online Backend and Frontend IDs. The Backend proves possession of its own persistent deployment key at startup and renewal. Only an explicitly approved deployment can redeem game codes or manage sessions. Server account verification is deferred.
- Keep deployment keys and Backend JWTs off player machines. Only the device-scoped Frontend JWT crosses from UniSpyClient through the private pipe. Keep account tokens and refresh secrets inside UniSpyClient.
- Use request.info for device and connection identity, current Frontend token, optional Authenticator and ClientSession credentials. Authenticate the first WebSocket message before subscribing. Never inject a Frontend HTTP authorization header. Send session credentials only in response.info and exclude authentication fields from logs.
- Share one active ClientSession per logical Backend and user across games, services and replicas. Validate each launch binding separately. A service disconnect only detaches that connection. Explicit global sign-out revokes the shared session.
- Keep all shared identity, lease, routing and event state in PostgreSQL. Do not introduce Redis, sticky sessions or server account authentication. Keep local activity off UniSpyNet.
- Preserve Chat and QR forwarding and keep protocol calculations on the player device. Use explicit account links and verified personas. Never infer ownership from a nickname.
- Online launches use a device-bound DPoP JWT. Never take a Backend ID from the launcher or export the device private key. Keep launch identity stable through renewal. Only UniSpyNet may bind a launch to an approved cluster.
- Use the approved public HTTPS origin, fresh proofs and PostgreSQL replay protection. The internal request.info envelope carries online proofs. Keep Local enrollment and opaque credentials independent of the platform.
- Keep deployment (personal by default or shared) independent of authentication mode. Shared online uses a standalone approved key. Shared LAN requires Backend opt-in. Never load personal player secrets on a hosted service.
- In Shared mode keep player credentials on the originating connection. Check connection generation on replies. Only accept a new connection through independent player authentication or a verified, unexpired continuation on the same launch. Do not infer identity from IP, nickname, listener or the most recent login.
- Keep listener leases and broker streams transport-scoped. Validate player recipients and current stream ownership before delivery or acknowledgement. Do not log Shared game payloads.
