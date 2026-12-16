# UniSpy containers

Run these commands from `docker/compose` with Docker Compose v2. Copy
`../.env.example` to `.env` for local overrides. The default stack includes
PostgreSQL, Redis and the Python backend. Frontends share the image built
by the backend. Rebuild after changing Python code or dependencies.

```sh
docker compose up -d --build --wait
docker compose --profile gamespy up -d --build
docker compose up -d gamespy-pcm
docker compose --profile ea --profile sce up -d
docker compose --profile '*' config --quiet
docker compose --profile '*' down
```

## Separate startup

```sh
docker compose -f env.yml up -d --wait
docker compose -f backend.yml up -d --build --wait
docker compose -f dnsmasq.yml up -d
```

These files share the project and network named `unispy`. Compose may
report other modules as orphans. Avoid `--remove-orphans` during partial
deployments. For an existing manually created network, set
`UNISPY_EXTERNAL_NETWORK=true`. Standalone backend startup requires reachable
PostgreSQL and Redis. Readiness uses POST /health/ready and checks both.

## Modules

| Profile | Services |
| --- | --- |
| gamespy | gamespy-chat, gamespy-gcdkey, gamespy-gs, gamespy-pcm, gamespy-psp, gamespy-qr, gamespy-sb, gamespy-natneg, gamespy-web |
| gamespy-extended | gamespy-pt, gamespy-arcade, gamespy-bfmc, gamespy-account_web, gamespy-brigades, gamespy-direct2game |
| activision, bioware, team17, public_api | One container per profile |
| publishers | All ten services from the previous two rows |
| ea, sce, dwc | One launcher per family |
| ssl-edge, matchbot | SSL Edge with GameSpy Web, or MatchBot with GameSpy Chat |
| gtr, urs, dnsmasq | Game traffic relay, URS or local DNS |
| relay | QUIC player adapter |

Configure [protocol credentials](../docs/protocols-compose.md),
[DWC](../docs/dwc/README.md) and [SSL Edge](../docs/ssl-edge.md) before
enabling their profiles. The wildcard profile requires all credentials.
For QUIC, set UNISPY_RELAY_CONFIG to the backend container path of the
server JSON and bind to 0.0.0.0 on UDP 4433. Place player.json and keys in
UNISPY_PLAYER_DIR, referenced inside the container under /run/player.
Use player mode relay or auto, bind 0.0.0.0 and point the player to
backends on the Compose network. Local UDP 37900 and 37901 forward to
27900 and 27901 to avoid collisions with GameSpy.

## Data and upgrades

New PostgreSQL volumes run [common/init.sql](../common/init.sql) once.
Back up existing volumes and follow the [migration instructions](../docs/protocols-compose.md)
before switching. Inspect the old containers' mounts and set
UNISPY_POSTGRES_VOLUME and UNISPY_REDIS_VOLUME to the existing volume
names before starting. Stop the old deployment and remove stopped
containers with conflicting names while retaining their data volumes.
Keep the database major version compatible. Avoid down -v for persistent data.

The checked-in configuration is for local development. For deployment,
set UNISPY_CONFIG_FILE to a private JSON path relative to the repository
root and match the database and Redis passwords in .env. Keep the default
container hostnames. Database, Redis and backend ports bind to loopback by
default. Review frontend port mappings before exposing them.
