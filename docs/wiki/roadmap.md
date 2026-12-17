# Roadmap

| Stage | Scope |
| --- | --- |
| Implemented | Native game listeners, shared contracts, HTTP commands, WebSocket events, per-UUID registration ownership, optional QUIC relay and shared game-facing TLS. |
| In progress | Running the protocol frontend on the user's device while maintaining existing deployment options. |
| Planned | Load a trusted certificate at startup, verify the backend over HTTPS and WSS, then log in with a registered UniSpyNet account. The backend issues and validates JWTs. |

See [authentication](../architecture.md#15-authentication-architecture) and [deployment](../architecture.md#16-deployment-architecture) for the separate current and target diagrams. GameSpy Web Auth has its own certificate flow.
