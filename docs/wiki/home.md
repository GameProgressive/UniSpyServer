# UniSpyServer

UniSpyServer brings legacy multiplayer services to a Python stack. Protocol frontends speak the game's native wire format. A FastAPI backend handles business rules and stores shared state in PostgreSQL.

## Where to start

| Your goal | First steps |
| --- | --- |
| Connect a game | Check [compatibility](compatibility.md), then [choose a connection method](connect.md). |
| Host a server | Follow [Quick start](quick-start.md) and select a [protocol deployment](../protocols-compose.md). |
| Upgrade an installation | Back up your data and follow [database migrations](../database-migrations.md). |
| Understand the code | Start with [architecture](../architecture.md), then follow a [Chat command](../architecture.md#8-protocol-processing). |
| Add a protocol | Read [the implementation checklist](../architecture.md#17-adding-a-protocol) and [testing guide](../architecture.md#18-testing-architecture). |

## Platforms

[GameSpy](../gamespy-services.md) · [Nintendo DWC](../dwc/README.md) · [Electronic Arts](../ea/sessions.md) · [Sony](../sce/network.md) · [Other publishers](../protocols.md)

## Project status

This guide follows the **develop** branch. The current internal API uses HTTP and WebSockets. Keep it on a trusted network. Device-side deployment, UniSpyNet login, JWTs and backend HTTPS are described in the [roadmap](roadmap.md).

[Source and credits](../../.github/README.md) · [UniSpySDK](https://github.com/GameProgressive/UniSpySDK) · [GameSpyDocs](https://github.com/GameProgressive/GameSpyDocs) · [Report an issue](https://github.com/GameProgressive/UniSpyServer/issues/new/choose)
