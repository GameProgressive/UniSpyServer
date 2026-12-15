# UniSpy service boundaries

Each Python service ships with its own package and `src/core`. A frontend
translates GameSpy packets into shared models and serializes responses.
The backend handles business logic, persistence and service lifecycle.
Both services communicate over the network. Neither imports the other.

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
   failed responses. See `src/frontends/tests/shared_contract_tests.py`.

For example, Chat NICK uses `core.contracts.chat.requests.NickRequest`.
The frontend parser produces a subclass, and the backend validates JSON
into the plain shared class without importing the parser.

## Checks

Run `python scripts/ci/architecture.py` from the repository root. The check
includes function-local imports and literal dynamic imports. Integration
tests may import both services. Live CI jobs expose only one service and
core to each Python process via separate search paths. See [CI](ci-cd.md)
for disposable service requirements.
