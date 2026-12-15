# Optional protocol containers

Use the overlays from the repository root. The PostgreSQL overlay follows the file order in [common/init.sql](../common/init.sql). The server overlay extends the existing backend and adds five independent Compose profiles. Docker Compose v2 and the external `unispy` network are assumed.

## Database

Create the network once if it does not exist. For a **new PostgreSQL volume** start the infrastructure with both initialization overlays.

```sh
docker network inspect unispy >/dev/null 2>&1 || docker network create unispy
docker compose -f docker-compose-unispy-env.yml \
  -f docker-compose-dwc-init.yml \
  -f docker-compose-protocols-init.yml up -d
```

PostgreSQL runs the base schema, shared protocol upgrade, DWC, EA, SCE and publisher scripts in order on initial creation. The overlays also mount the SQL subdirectories used by relative includes.

For an **existing database**, back it up, stop backend writers and confirm the [shared migrations](../common/migrations/schema_p1.md) and [DWC upgrade](dwc/README.md) have already run. Connect psql to the intended database and run only the missing upgrades, once each, in order.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/ea.sql
psql -X -v ON_ERROR_STOP=1 -f common/migrations/sce.sql
psql -X -v ON_ERROR_STOP=1 -f common/migrations/publishers.sql
```

Keep the base database volume intact. The init directory has no upgrade effect on existing databases.

## Start listeners

Verify that `common/config.json` uses container-reachable database, Redis and backend addresses. Store private credentials outside the source tree. Supply `UNISPY_GATEWAY_RPC_TOKEN` through the runtime environment. Use the same random value on the backend and all listener containers, at least 32 printable ASCII characters without spaces. Keep the backend RPC port private. Review the base files' host port mappings for PostgreSQL, Redis, GameSpy and the backend separately.

The following example starts the backend and three HTTP listeners on loopback. Specify the desired services after `up -d` to avoid starting the other unprofiled GameSpy listeners.

```sh
docker build -t unispy-python .
export UNISPY_EA_SERVICES=Crysis2
export UNISPY_PUBLISHERS_SERVICES=TonyHawk,Team17
docker compose -f docker-compose-unispy-server.yml \
  -f docker-compose-protocols-server.yml \
  --profile ea --profile publishers up -d ea publishers
curl -f http://127.0.0.1:8099/webdata/pc/permissions.xml
curl -f -H 'Host: www.thugonline.com' http://127.0.0.1:8112/levels/dir_list.txt
curl -f -H 'Host: www.team17.com' http://127.0.0.1:8113/gamespy/web/motd/1073/english
```

Each profile shares its name with the service it starts. The launcher accepts comma-separated listener names or `all`. Selecting a bundled listener also enables the corresponding companion sockets. The defaults below apply when no service selection has been exported.

| Profile | Selection variable | Default listeners |
| --- | --- | --- |
| ea | `UNISPY_EA_SERVICES` | Theater, CNCOnline, CNCLadder, CNCMangler, Crysis2 |
| sce | `UNISPY_SCE_SERVICES` | MUIS, MAS, MLS, DME, SVO, DNAS |
| publishers | `UNISPY_PUBLISHERS_SERVICES` | PT, Arcade, BFMC, AccountWeb, Brigades, Direct2Game, NWMaster, TonyHawk, Team17, PublicAPI |
| matchbot | `UNISPY_CNC_MATCHBOT_*` | One outbound client using the chat service |
| urs | `UNISPY_URS_*` | One UDP relay node with a separate control API |

The profile reserves its full port list even if only a subset of the listeners is selected. The overlay binds host ports to 127.0.0.1 by default. Set `UNISPY_PROTOCOLS_HOST_IP` to an assigned IPv4 address for a controlled deployment. MUIS administration (8171), DNAS (18111), PublicAPI (8114) and URS administration (30720) stay on host loopback. Other containers on the shared network can reach those listeners directly, so limit network membership to trusted services. Keep legacy authentication and unverified uploads away from public networks.

| Profile | TCP ports | UDP ports |
| --- | --- | --- |
| ea | 4325, 8099, 8100, 18051, 18056, 18270, 18275, 42127 | 4321–4324, 18056, 18275 |
| sce | 8171, 10058, 10060, 10071, 10075, 10078, 10079, 18111, 31313 | 3657, 10070, 10079 |
| publishers | 8083–8085, 8101, 8102, 8110, 8112–8114 | 5121 |
| matchbot | None | None |
| urs | 30720 | 31000–31031 |

The `sce` service now reads `UNISPY_MEDIUS_RSA_N`, `UNISPY_MEDIUS_RSA_D` and
`UNISPY_MAS_PS3_HELLO_FILE`. For PS3, put the template in the SCE mount
(`UNISPY_PROTOCOLS_SCE_TLS_DIR`) and set the path inside the container, for
example `/run/unispy/sce/hello.bin`. The backend-only directory is inaccessible
to this listener. Keep account configuration and database credentials on the
backend.

For additional NWMaster addresses or custom listener ports, adjust the corresponding mappings. The EA container selects its assigned IPv4 address for the four Mangler sockets. Client-visible hostnames and ports for FESL, Medius and SVO need to match the network clients use to reach the server.

## Optional relay and presence notifications

The `urs` profile needs a separate `UNISPY_URS_API_TOKEN` of at least 32 printable ASCII characters without spaces on the backend and relay. Set `UNISPY_URS_ADVERTISE_IP` to an IPv4 address reachable by clients. Compose reserves 32 UDP ports by default. The `UNISPY_URS_PORT_START` and `UNISPY_URS_PORT_END` settings control both the published range and the node allocation pool.

Set `UNISPY_URS_API_URL` on the backend to enable relay allocation. The backend requires HTTPS for a remote control API except on loopback. For an isolated Compose network with trusted containers only, explicitly set `UNISPY_URS_ALLOW_PRIVATE_HTTP=1` and `UNISPY_URS_API_URL=http://urs:30720`. Keep that HTTP exception disabled on other networks. Leave the URL unset to keep the normal direct path.

For optional BFMC clan notifications, set `UNISPY_BFMC_NOTIFICATIONS=1` and start the existing `pcm` service with this overlay. Both the backend and presence service receive the shared `UNISPY_GATEWAY_RPC_TOKEN`.

## Upgrading listener keys and stored content

Update the backend and listeners together. The JSON command contracts changed.
For existing publisher databases apply
[`th_asset_encoding.sql`](../common/migrations/th_asset_encoding.sql)
before deploying. Fresh installations already include the column. Existing
packed resources keep their original bytes. Newly published binary MOTDs
are marked for encryption at delivery.

| Frontend | Private settings | Container directory |
| --- | --- | --- |
| EA | `UNISPY_FESL_LOGIN_CRYPTO_PRIVATE_KEY_FILE` and the [Crysis 2 keys and salts](ea/titles.md) | `/run/unispy/ea` |
| SCE | `UNISPY_SCE_DNAS_MATERIAL_FILE` | `/run/unispy/sce` |
| Publishers | `UNISPY_NWMASTER_CREATION_KEY_FILE` | `/run/unispy/publishers` |

The publisher directory comes from `UNISPY_PROTOCOLS_PUBLISHERS_DIR`
(default `/etc/unispy/protocols/publishers`). Reuse the existing keys
when moving files. Keep the DNAS registry master seed on the backend.

## Private files and protocol setup

The backend receives `UNISPY_PROTOCOLS_BACKEND_DIR` (default `/etc/unispy/protocols/backend`) as a read-only mount at `/run/unispy/backend`. Backend file settings such as `UNISPY_MAS_USERS_FILE` must reference paths inside the container. The listener containers receive separate certificate directories. Keep private keys out of the repository and upload directories.

For signed GameSpy requests, place the login signing key in the separate `UNISPY_PROTOCOLS_WEB_DIR` directory (default `/etc/unispy/protocols/web`). Set `UNISPY_AUTH_KEY` to its path under `/run/unispy/web` and `UNISPY_AUTH_PUBLIC_KEY` to its matching public PEM under `/run/unispy/backend`. Start the web service as well when clients need to obtain login certificates.

| Additional listener | Host directory setting | Required PEM files |
| --- | --- | --- |
| FESL | `UNISPY_PROTOCOLS_EA_TLS_DIR` (default `/etc/unispy/protocols/ea`) | `fesl.crt`, `fesl.key` |
| BlazeRedirector | Same EA directory | `blaze.crt`, `blaze.key` |
| NP | `UNISPY_PROTOCOLS_SCE_TLS_DIR` (default `/etc/unispy/protocols/sce`) | `np.crt`, `np.key` |

Prepare these files before selecting those listeners or requesting all EA or SCE services. FESL defaults to TLS in Compose. Other listener-specific requirements include the Blaze target, Medius key material, DNAS registration and operator-supplied game data.

- [FESL and Theater](ea/sessions.md), [C&C and MatchBot](ea/cnc.md), [Crysis 2 and Blaze](ea/titles.md)
- [Medius](sce/accounts.md), [NP, DNAS and SVO](sce/network.md)
- [NWMaster](publishers/bioware.md), [Tony Hawk and Team17](publishers/content.md), [Direct2Game](publishers/direct2game.md)

Validate a combined configuration without printing expanded secrets using `docker compose -f docker-compose-unispy-server.yml -f docker-compose-protocols-server.yml --profile '*' config --quiet`.
