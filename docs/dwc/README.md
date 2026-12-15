# Nintendo DWC

DWC adds 11 services to the Python frontend and backend. Global Terminal has
one TCP port for each generation, so enabling everything registers 12 listeners.
The existing GameSpy launcher keeps DWC off until you select it.

## Database

Use PostgreSQL with the same connection settings and owner as GameSpy.
Back up the database before upgrading. Check the installed schemas first.

```sql
SELECT to_regclass('common.partner_issuers'), to_regnamespace('dwc');
```

- For an existing database with partner authentication and no dwc schema,
  run the following command **once** from the repository root.
- For an older release, follow the [schema upgrades](../../common/migrations/schema_p1.md)
  through the partner registry first.
- For a new empty database, run `psql -X -f common/init.sql` instead. It includes
  the DWC migration. Never reload the GameSpy seed into an existing database.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/dwc.sql
```

The migration creates the dwc schema in one transaction. The entry script
uses psql relative includes and requires the adjacent dwc directory. Existing
schemas cause an error. A separate runtime role needs schema usage, table
access and sequence privileges. DWC creates no default issuer, catalog
of title keys, live events or downloadable game files.

## Start the processes

Generate one random service token per deployment, for example with
`openssl rand -hex 32`. Store it in a private runtime secret store. Supply
the same value as `UNISPY_DWC_RPC_TOKEN` on both processes. Use at least
32 printable ASCII characters without spaces. Keep backend port 8080 and
any plaintext upstreams private. The internal token authenticates the
frontend process. Each publication API has its own credential.

Use the existing Python 3.12 environment and set `UNISPY_CONFIG` to the
absolute path to your private configuration. Apply the migration and set
the required backend credentials for each service before restarting the
backend. The following example uses one local frontend and one backend.
Run each command in its own shell with the shared settings.

```sh
PYTHONPATH=src python -m uvicorn backends.routers.home:app --host 127.0.0.1 --port 8080
```

```sh
export UNISPY_DWC_SERVICES=NAS,GameStats2,DLS1
export UNISPY_DWC_BIND_IP=127.0.0.1
PYTHONPATH=src python -m frontends.dwc.server_launcher
```

Use `python -m frontends.app` for a combined GameSpy and DWC frontend.
Run only one launcher on a given address and port. Set `UNISPY_DWC_SERVICES=all`
to start every DWC listener. An explicit comma-separated list overrides
the server entries in the configuration. If the variable is absent the
launcher selects configured DWC entries by registry name. Without such
entries the standalone launcher starts all listeners and the combined
launcher starts none.

## Listener reference

The default bind IP is 0.0.0.0. Set `UNISPY_DWC_BIND_IP` to change the default,
or use the corresponding registry name as a server configuration entry with
a stable UUID, listening address and port. A service-specific bind variable
takes precedence. Specify a literal address such as `127.0.0.1:8090` or
`[::1]:8090`. The last column gives the portion between `UNISPY_` and `_BIND`.

| Registry name | Transport and port | Configuration prefix |
| --- | --- | --- |
| [NAS](nas.md) | HTTP 8090 | NAS |
| [GameStats2](gamestats2.md) | HTTP 18087 | DWC_GAMESTATS2 |
| [DLS1](content.md) | HTTP 8091 | DLS1 |
| [WAPP](content.md) | HTTP 8098 | WAPP |
| [WiiConnect24](wii.md) | HTTP 8097 | WIICONNECT24 |
| [MKWRace](wii.md) | HTTP 8086 | MKW_RACE |
| [PokemonGTS](gts.md) | HTTP 8087 | PKMN_GTS |
| [PokemonValidation](pokemon.md) | HTTP 8088 | PKMN_VLDT |
| [PokemonGameSync](pokemon.md) | HTTP 8089 | PKMN_GAMESYNC |
| [PokemonPlaza](pokemon.md) | HTTP 8092 | PKMN_PLAZA |
| [PokemonGlobalTerminalGen4](pokemon.md) | TCP 12400 | PKMN_GLOBAL_TERMINAL_GEN4 |
| [PokemonGlobalTerminalGen5](pokemon.md) | TCP 12401 | PKMN_GLOBAL_TERMINAL_GEN5 |

Plaza uses 8092 to avoid the NAS port on a shared host. GameStats2 dispatches
Pokémon title requests locally, sharing the GTS and Plaza challenge stores
with the dedicated listeners. Set each listener's `_MAX_REQUESTS_PER_SEC_PER_IP`
using the same prefix to override its 120 requests per second per peer.
Zero disables this limit. The frontend uses the direct TCP peer address.
A reverse proxy counts as one peer. Never grant CSV access to an untrusted
proxy's IP. Restrict `/internal/` routes at the network boundary.

Verify startup from the backend host. A service registration indicates a
running listener. Individual titles still need their configuration.

```sh
curl -fsS http://127.0.0.1:8080/services -H 'Content-Type: application/json' --data '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":{"protocol":"dwc","online":true}}'
curl -fsS http://127.0.0.1:8090/
```

## Client compatibility

NAS requires a password by default. For clients that omit it, review the
[legacy policy and partner rules](nas.md) before enabling compatibility
on an isolated network. Configure the NAS issuer, its allowed game names,
the DLS1 host and private GameStats2 keys. Game Sync sessions are issued
by a trusted provider. No public token minting endpoint is provided.

For TLS, point a separate [SSL Edge](../ssl-edge.md) instance at the
desired HTTP listener, for example `UNISPY_SSL_EDGE_UPSTREAM_ADDR=127.0.0.1:8090`.
Leave PROXY protocol off. Preserve the existing GameSpy upstream if it
shares the host. Use a separate address or port for the second edge.
Keep legacy protocols disabled on public networks. Test each game's
routing, certificate chain and downloadable assets on the intended console.

## Compose

On a new PostgreSQL volume only, use the DWC initialization overlay together
with the existing environment file. The overlay mounts the migration and
its relative includes. Existing volumes require the psql upgrade above.

```sh
docker compose -f docker-compose-unispy-env.yml -f docker-compose-dwc-init.yml up -d
```

After setting the shared RPC token and service-specific variables in the
runtime environment, start the optional profile.

```sh
docker build -t unispy-python .
docker compose -f docker-compose-unispy-server.yml --profile dwc up -d
```

This profile publishes the default ports. Adjust mappings for your network
and restrict access before starting it. Use container-reachable backend,
database and Redis addresses. Keep secrets outside the mounted source tree.

## Internal ranking exchange

GameStats2 resolves a title's stream parameters through the protected REST
route before decoding a signed ranking operation. The salt stays on the
backend. The frontend submits parsed fields and the challenge proof, including
a failure indication when decoding fails. The backend consumes the challenge
in the business transaction. Avoid retrying a lost response to a mutation.
