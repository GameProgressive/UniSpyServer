# UniSpy containers

For a fresh source checkout run `python3 docker/configure.py` once from the repository root. It generates private `common/config/backend.json`, `common/credentials/` and `docker/compose/.env` files. For existing volumes, migrate credentials from the previous deployment instead. The template is `common/backend.example.json`.


Run these commands from `docker/compose` with Docker Compose v2. Add optional overrides from `../.env.example` to the generated `.env` without replacing the credentials. The default stack includes
PostgreSQL and the Python backend. Frontends share the image built
by the migrate service. Rebuild after changing Python code or dependencies.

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
```

These files share the project and network named `unispy`. Compose may
report other modules as orphans. Avoid `--remove-orphans` during partial
deployments. For an existing manually created network, set
`UNISPY_EXTERNAL_NETWORK=true`. Standalone backend startup requires reachable
PostgreSQL. Readiness uses POST /health/ready and checks PostgreSQL.

## Modules

| Profile | Services |
| --- | --- |
| gamespy | gamespy-chat, gamespy-cdkey, gamespy-gs, gamespy-pcm, gamespy-psp, gamespy-qr, gamespy-sb, gamespy-natneg, gamespy-web |
| gamespy-extended | gamespy-pt, gamespy-arcade, gamespy-bfmc, gamespy-account_web, gamespy-brigades, gamespy-direct2game |
| activision, bioware, team17, public_api | One container per profile |
| publishers | All ten services from the previous two rows |
| ea, sce, dwc | One container per protocol within each platform file |
| matchbot | MatchBot with GameSpy Chat |
| quic | [Shared QUIC v2 relay](../docs/shared-quic.md) |
| quic-player | Local v2 UDP adapter on a separate Linux host |
| urs | [UniSpy Relay Server](../docs/publishers/urs.md) for shared UDP sessions |
| relay | QUIC server frontend, GameSpy QR and NATNEG |
| relay-player | Local player adapter on a separate Linux host |

Configure [protocol credentials](../docs/database-migrations.md),
[DWC](../docs/dwc/README.md) and [listener TLS](../docs/tls.md) before
enabling their profiles. The wildcard profile requires all credentials.
For [QUIC](../docs/quic-relay.md), move server.json and the server keys
into UNISPY_RELAY_DIR. Use paths under /run/relay, bind 0.0.0.0 on UDP
4433 and set UNISPY_RELAY_HOST to the host address. The backend no longer
opens this port. Set CONFIG.gamespy.natneg.mode=direct to disable relay selection.

Run the player adapter on the game machine. Place player.json and its keys
in UNISPY_PLAYER_DIR with container paths under /run/player. Use Linux host
networking and IPv4 loopback. Build the image with `docker compose build migrate`
and start only `docker compose up -d relay-player`. For a same-host test use
unused player ports (e.g. 37900 and 37901) to avoid collisions with GameSpy.
On platforms without host networking, use the Python launcher.

## Data and upgrades

The migrate service upgrades PostgreSQL before the backend starts.
Back up existing volumes and follow the [migration instructions](../docs/database-migrations.md)
before switching. Inspect the old containers' mounts and set
UNISPY_POSTGRES_VOLUME to the existing volume
name before starting. Stop the old deployment and remove stopped
containers with conflicting names while retaining their data volumes.
Keep the database major version compatible. Avoid down -v for persistent data.

The checked-in configuration is for local development. For deployment,
edit private copies of the files under common/config/ and match the database passwords in .env. Keep the default
container hostnames. Database and backend ports bind to loopback by
default. Review frontend port mappings before exposing them.

### NATNEG gameplay ports

For a public Docker deployment, set `CONFIG.gamespy.natneg.public_ip` to the IPv4
address reachable by players. Without it, NATNEG uses its specific bind address
or the local interface selected for the client, which may be container-private.
Forward UDP 27901 and 30001–30064 unchanged to the same NATNEG instance.
Remove the old gtr profile and UDP 10086 mapping.

Direct connections and explicitly configured URS allocations keep their
own endpoints. For local fallback the backend selects two observed endpoints.
Both must reach the same NATNEG listener. Disjoint pairs share its main port.
A conflicting pair reserves one extra port before CONNECT. If the pool is
full negotiation fails without replacing an active pair. Both peers must
send a matching CONNECT_PING before gameplay. Idle bindings expire after
30 seconds. The QUIC adapter maintains its own per-session loopback ports.

### Upgrade to PostgreSQL notifications

Stop all backend workers before switching. From the source root, run
`python docker/configure.py --upgrade` to remove obsolete cache settings
while preserving existing database credentials. The migration service installs
the temporary tables and moves the chat tables automatically. Short-lived
login tickets from the old cache expire at cutover. Allow the partner replay
window to drain before reopening traffic.

## Optional standalone DNS

Direct mode, the QUIC player, the relay server and the backend leave DNS
to the user. No Compose service starts DNS or mounts its configuration.
To run DNS on the player's machine, edit `common/dns/dns.json` and run
this command from the repository root in a separate terminal.

```sh
PYTHONPATH=src python -m frontends.dns.applications.server_launcher
```

The `enabled` flag controls only this standalone launcher. Stop it with Ctrl+C.
DNS defaults to IPv4 loopback on UDP and TCP port 53. Binding 53 may require
permission. Starting DNS does not change system DNS. Prefer routing just the
listed suffixes to the listener. If using it as the system resolver, other
requests go to the configured upstream servers. Restore the previous DNS
settings before stopping the DNS service.

Each entry matches the domain itself and all subdomains, independent of case.
All groups apply together. Remove unused groups, especially shared web hosts
such as www.team17.com. Matching A queries return target_address. Matching
AAAA queries receive no records. DNS changes addresses only, so the game's
destination port must also be served locally. The QUIC player handles NATNEG
and optional QR traffic, not every game service.
