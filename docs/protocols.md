# EA, Sony and publisher services

All listeners run in Python. The [architecture](architecture.md) uses the existing service registry, shared Pydantic contracts, frontend socket ownership and backend transactions. This guide describes the implemented paths and their limits. Each title guide lists its data requirements.

## Database and launch

Use one PostgreSQL database. For a new installation, follow [the schema guide](../common/migrations/schema_p1.md) and use `common/init.sql`. For a database with the common partner registry and DWC already installed, back up the database, pause writers and apply these one-time transactions in order. Keep the adjacent SQL directories in place.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/ea.sql \
    -f common/migrations/sce.sql -f common/migrations/publishers.sql
```

The migrations create the ea, sce, activision, bioware, team17 and public_api schemas and add publisher tables to gamespy. Grant schema, table and sequence privileges to the runtime role if needed. Existing GameSpy and DWC listeners remain selectable independently. See [Compose deployment](protocols-compose.md) for container ports and private mounts.

Install the updated Python dependencies. Edit the JSON files in common/config/. Share a random `shared.json → options.gateway.rpc_token` between the trusted backend and the new gateway processes. Use at least 32 printable ASCII characters without spaces. Keep internal RPC private. The wire envelopes can carry credentials and must travel over loopback or a protected network. Do not log request bodies.

Example for a local test with a backend URL of http://127.0.0.1:8080 in the configuration, running each command in a shell with the same exported settings.

```sh
export PYTHONPATH=src
# frontend.json → options.gateway.bind_ip = 127.0.0.1
# ea.json → options.ea.services = Theater,Crysis2
# sce.json → options.sce.services = MUIS,MAS,MLS,DME,SVO
# frontend.json → options.publishers.services = PT,Team17,PublicAPI
python -m uvicorn backends.routers.home:app --host 127.0.0.1 --port 8080
```

```sh
python -m frontends.ea.server_launcher
python -m frontends.sce.server_launcher
python -m frontends.deployments.publishers
```

Alternatively the direct-mode combined launcher `python src/frontends/app.py` adds explicitly selected listeners to GameSpy. It starts none of the new groups by default unless configured in the JSON server map. Standalone group launchers use the configured listeners or all listeners if no selection exists. Setting a group variable to `all` includes TLS services. Supply certificates before starting NP or Blaze. Configure FESL TLS when credentials cross a network.

Listener names and overrides are defined in [listeners.py](../src/core/contracts/listeners.py). The environment bind takes precedence over JSON and protocol defaults. Use a literal IP and port. Multiple binds get independent service IDs. Most public listeners default to 0.0.0.0. MUIS administration, DNAS, PublicAPI and Mangler default to loopback. Mangler requires an assigned IPv4 address. Limit unauthenticated legacy traffic to controlled networks.

## Service coverage

| Selection | Implemented paths and operating limits |
| --- | --- |
| [FESL, Theater](ea/sessions.md) | Login, personas, entitlements, GameSpy grants, host and join, TCP and UDP. Run Theater client and host listeners in the same process. |
| [CNCOnline, CNCLadder, CNCMangler, MatchBot](ea/cnc.md) | Title resources, saved reports, four-port address discovery and PeerChat quickmatch. Reports are unverified. MatchBot runs separately. |
| [Crysis2, BlazeRedirector](ea/titles.md) | Webdata, telemetry and Fire GetServerInstance. Supply the destination Blaze server. |
| [MUIS, MAS](sce/accounts.md) | Medius discovery, account sessions, stats and leaderboards. Provide the console handshake data. |
| [MLS, DME](sce/world.md) | Lobby admission, channels, chat, games, clans, reports, TCP and UDP delivery. Co-locate the sockets for active peers. |
| [DNAS, NP, SVO](sce/network.md) | Enrolled titles, local NP accounts and discovery, Warhawk boot and login. No production trust chain is supplied. |
| [PT, Arcade](publishers/arcade.md) | Versioning, patch tracking, subscriptions, community assets, Arena and RA3. Supply historical assets separately. |
| [AccountWeb, BFMC](publishers/accounts.md) | Local recovery queue, stats, clan administration and optional GPCM notifications. |
| [Brigades](publishers/brigades.md), [Direct2Game](publishers/direct2game.md) | SOAP group membership, messages, history, store and entitled downloads. No external mail or payment processing. |
| [URS](publishers/urs.md) | Optional, separate authenticated UDP relay for NATNEG and PeerChat. Single node. |
| [NWMaster](publishers/bioware.md) | BioWare UDP discovery, account, presence and game server operations. |
| [TonyHawk, Team17](publishers/content.md) | Content catalogues, downloads and moderated Tony Hawk uploads. |
| [PublicAPI](publishers/public-api.md) | Game catalogue, server browser, rankings, statistics, events and private profile claims. |

`POST /services with data.online=true` on the private backend shows active registrations. Opening every group adds 33 registered listeners. URS adds one more. The three additional Mangler reply sockets are owned by the base listener.

## Verification

The [CI guide](ci-cd.md) describes the isolated PostgreSQL and Redis runs. Hardware compatibility, retail keys and production throughput require independent testing. No console credentials or game archives are included in these migrations.

## Private protocol RPC migration

Deploy frontend and backend from the same revision. The legacy paths
`/internal/protocols/{name}` and `/internal/dwc/{service}` have been removed.
Public game ports and game packet formats are unchanged. Drain existing sockets
before switching revisions. Upgrade the backend and its listeners together.

FESL, Theater, NP, MUIS, MAS, MLS and DME use command-specific RPCs.
The frontend resolves wire commands through the allowlists in
`core.contracts.ea` and `core.contracts.sce`. It posts the decoded command and
socket metadata to the corresponding typed route. The backend validates the
operation, listener and transport before executing business logic. Each route
has its own request, handler, result and response types. Examples include
`/EA/FESL/LoginHandler`, `/EA/Theater/CreateGameHandler`,
`/SCE/MLS/JoinChannelHandler` and `/SCE/DME/BindAddressHandler`.
Connection setup, keepalive and teardown use distinct commands. Crypto-only
handshake flights complete locally. The old frame endpoint is unavailable.

DWC and the other packet-oriented listeners continue to use
`core.contracts.routes.route_for`. No RPC path accepts an arbitrary module
name. Family-specific bearer checks and streaming limits run before JSON
parsing.
