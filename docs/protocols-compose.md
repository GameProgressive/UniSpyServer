# Optional protocol containers

Follow the [Docker guide](../docker/README.md) from the repository root. New volumes run [common/init.sql](../common/init.sql) once.

```sh
docker compose -f docker/compose/env.yml up -d --wait
```

For an **existing database**, back it up, stop backend writers and confirm the [shared migrations](../common/migrations/schema_p1.md) and [DWC upgrade](dwc/README.md) have already run. Connect psql to the intended database and run only the missing upgrades, once each, in order.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/ea.sql
psql -X -v ON_ERROR_STOP=1 -f common/migrations/sce.sql
psql -X -v ON_ERROR_STOP=1 -f common/migrations/publishers.sql
```

Keep the base database volume intact. The init directory has no upgrade effect on existing databases.

## Start listeners

Verify that `common/config/` uses container-reachable database, Redis and backend addresses. Store private credentials outside the source tree. Supply `shared.json → options.gateway.rpc_token` in shared.json. Use the same random value on the backend and all listener containers, at least 32 printable ASCII characters without spaces. Keep the backend RPC port private. Review the base files' host port mappings for PostgreSQL, Redis, GameSpy and the backend separately.

The following example starts the backend and three HTTP listeners on loopback. Specify the desired services after `up -d` to avoid starting unrelated listeners.

```sh
# ea.json → options.ea.services = Crysis2
docker compose -f docker/compose/compose.yml up -d --build ea activision team17
curl -f http://127.0.0.1:8099/webdata/pc/permissions.xml
curl -f -H 'Host: www.thugonline.com' http://127.0.0.1:8112/levels/dir_list.txt
curl -f -H 'Host: www.team17.com' http://127.0.0.1:8113/gamespy/web/motd/1073/english
```

EA and SCE accept comma-separated listener names or `all`. Selecting a bundled listener also enables the corresponding companion sockets. The defaults below apply when no service selection has been exported.

| Profile | Selection variable | Default listeners |
| --- | --- | --- |
| ea | `ea.json → options.ea.services` | Theater, CNCOnline, CNCLadder, CNCMangler, Crysis2 |
| sce | `sce.json → options.sce.services` | MUIS, MAS, MLS, DME, SVO, DNAS |
| publishers | Compose service names | PT, Arcade, BFMC, AccountWeb, Brigades, Direct2Game, NWMaster, TonyHawk, Team17, PublicAPI |
| matchbot | `ea.json → options.cnc_matchbot` | One outbound client using the chat service |
| urs | `relay.json → options.urs` | One UDP relay node with a separate control API |

EA and SCE reserve their full port lists even when a subset of listeners is selected. Individual publisher containers publish only their own ports. These modules bind host ports to 127.0.0.1 by default. Set `UNISPY_PROTOCOLS_HOST_IP` to an assigned IPv4 address for a controlled deployment. MUIS administration (8171), DNAS (18111), PublicAPI (8114) and URS administration (30720) stay on host loopback. Other containers on the shared network can reach those listeners directly, so limit network membership to trusted services. Keep legacy authentication and unverified uploads away from public networks.

| Profile | TCP ports | UDP ports |
| --- | --- | --- |
| ea | 4325, 8099, 8100, 18051, 18056, 18270, 18275, 42127 | 4321–4324, 18056, 18275 |
| sce | 8171, 10058, 10060, 10071, 10075, 10078, 10079, 18111, 31313 | 3657, 10070, 10079 |
| publishers | 8083–8085, 8101, 8102, 8110, 8112–8114 | 5121 |
| matchbot | None | None |
| urs | 30720 | 31000–31031 |

The `sce` service now reads `sce.json → options.medius.rsa_n`, `sce.json → options.medius.rsa_d` and
`sce.json → options.mas.ps3_hello_file`. For PS3, put the template in the SCE mount
(`UNISPY_PROTOCOLS_SCE_TLS_DIR`) and set the path inside the container, for
example `/run/unispy/sce/hello.bin`. The backend-only directory is inaccessible
to this listener. Keep account configuration and database credentials on the
backend.

For additional NWMaster addresses or custom listener ports, adjust the corresponding mappings. The EA container selects its assigned IPv4 address for the four Mangler sockets. Client-visible hostnames and ports for FESL, Medius and SVO need to match the network clients use to reach the server.

## Optional relay and presence notifications

The `urs` profile needs a separate `relay.json → options.urs.api_token` of at least 32 printable ASCII characters without spaces on the backend and relay. Set `relay.json → options.urs.advertise_ip` to an IPv4 address reachable by clients. Compose reserves 32 UDP ports by default. The `relay.json → options.urs.port_start` and `relay.json → options.urs.port_end` settings control both the published range and the node allocation pool.

Set `relay.json → options.urs.api_url` on the backend to enable relay allocation. The backend requires HTTPS for a remote control API except on loopback. For an isolated Compose network with trusted containers only, explicitly set `relay.json → options.urs.allow_private_http=1` and `relay.json → options.urs.api_url=http://urs:30720`. Keep that HTTP exception disabled on other networks. Leave the URL unset to keep the normal direct path.

For optional BFMC clan notifications, set `gamespy.json → options.bfmc.notifications=1` and start the `gamespy-pcm` service. Both the backend and presence service receive the shared `shared.json → options.gateway.rpc_token`.

## Upgrading listener keys and stored content

Update the backend and listeners together. The JSON command contracts changed.
For existing publisher databases apply
[`th_asset_encoding.sql`](../common/migrations/th_asset_encoding.sql)
before deploying. Fresh installations already include the column. Existing
packed resources keep their original bytes. Newly published binary MOTDs
are marked for encryption at delivery.

| Frontend | Private settings | Container directory |
| --- | --- | --- |
| EA | `ea.json → options.fesl.login_crypto_private_key_file` and the [Crysis 2 keys and salts](ea/titles.md) | `/run/unispy/ea` |
| SCE | `sce.json → options.sce_dnas.material_file` | `/run/unispy/sce` |
| Publishers | `bioware.json → options.nwmaster.creation_key_file` | `/run/unispy/publishers` |

The publisher directory comes from `UNISPY_PROTOCOLS_PUBLISHERS_DIR`
(default `/etc/unispy/protocols/publishers`). Reuse the existing keys
when moving files. Keep the DNAS registry master seed on the backend.

## Private files and protocol setup

The backend receives `UNISPY_PROTOCOLS_BACKEND_DIR` (default `/etc/unispy/protocols/backend`) as a read-only mount at `/run/unispy/backend`. Backend file settings such as `backend.json → options.mas.users_file` must reference paths inside the container. The listener containers receive separate certificate directories. Keep private keys out of the repository and upload directories.

For signed GameSpy requests, place the login signing key in the separate `UNISPY_PROTOCOLS_WEB_DIR` directory (default `/etc/unispy/protocols/web`). Set `gamespy.json → options.auth.key` to its path under `/run/unispy/web` and `gamespy.json → options.auth.public_key` to its matching public PEM under `/run/unispy/backend`. Start the web service as well when clients need to obtain login certificates.

| Additional listener | Host directory setting | Required PEM files |
| --- | --- | --- |
| FESL | `UNISPY_PROTOCOLS_EA_TLS_DIR` (default `/etc/unispy/protocols/ea`) | `fesl.crt`, `fesl.key` |
| BlazeRedirector | Same EA directory | `blaze.crt`, `blaze.key` |
| NP | `UNISPY_PROTOCOLS_SCE_TLS_DIR` (default `/etc/unispy/protocols/sce`) | `np.crt`, `np.key` |

Prepare these files before selecting those listeners or requesting all EA or SCE services. FESL defaults to TLS in Compose. Other listener-specific requirements include the Blaze target, Medius key material, DNAS registration and operator-supplied game data.

- [FESL and Theater](ea/sessions.md), [C&C and MatchBot](ea/cnc.md), [Crysis 2 and Blaze](ea/titles.md)
- [Medius](sce/accounts.md), [NP, DNAS and SVO](sce/network.md)
- [NWMaster](publishers/bioware.md), [Tony Hawk and Team17](publishers/content.md), [Direct2Game](publishers/direct2game.md)

Validate a combined configuration without printing expanded secrets using `docker compose -f docker/compose/compose.yml --profile '*' config --quiet`.
