# Optional protocol containers

Follow the [Docker guide](../docker/README.md) from the repository root. The [migration service](database-migrations.md) upgrades new and existing databases.
Back up existing volumes and stop previous workers before starting the new stack.

```sh
docker compose -f docker/compose/compose.yml up -d --build --wait
```

## Start listeners

Verify that `common/config/` uses container-reachable database and backend addresses. Store private credentials outside the source tree. Restrict backend port 8080 to trusted frontends. There is no frontend Bearer check on these REST routes. Review the base files' host port mappings for PostgreSQL, GameSpy and the backend separately.

## One host per platform

Install the frontend image on each platform host. Keep the same directory layout for the Compose files, configuration and required credentials. In each host's `common/config/frontend.json`, set `backend.url` to the private backend address, for example `10.0.0.10:8080`. Docker network aliases are local to a host. For MatchBot, set the optional top-level `peerchat` to the GameSpy Chat endpoint, for example `10.0.0.11:6667`. The backend host must bind `UNISPY_BACKEND_HOST` to its private interface and restrict access to trusted frontend hosts.

Run the following commands from the repository root, each on its own host. Set `UNISPY_PROTOCOLS_HOST_IP` in the Compose environment file to the assigned private address for EA and Sony. Leave management ports on loopback.

```sh
docker compose --env-file docker/compose/.env -f docker/compose/frontends/electronic_arts.yml up -d
docker compose --env-file docker/compose/.env -f docker/compose/frontends/sony_computer_entertainment.yml up -d
docker compose -f docker/compose/frontends/nintendo_wifi_connection.yml up -d
docker compose -f docker/compose/frontends/gamespy.yml --profile ssl-edge up -d
```

Each protocol runs its own launcher. Platforms on separate hosts can publish the same port. Within a host, reserve each address, port and transport combination once. A protocol can own several sockets, including Theater's TCP and UDP pairs. GameSpy SSL Edge forwards to `web:80` on the GameSpy host.

| Platform file | Default protocols | Additional profiles |
| --- | --- | --- |
| electronic_arts | Theater, C&C, Mangler, Crysis 2 | ea-fesl, ea-blaze, matchbot |
| sony_computer_entertainment | MUIS, MAS, MLS, DME, SVO, DNAS | sce-np |
| nintendo_wifi_connection | All eleven Nintendo protocols | None |
| gamespy | Core GameSpy | gamespy-extended, ssl-edge |

For example, to start just FESL on the EA host, run `docker compose --env-file docker/compose/.env -f docker/compose/frontends/electronic_arts.yml up -d electronic-arts-fesl`. The aggregate Compose file retains the ea, sce, dwc and gamespy profiles for single-host development. Stop the previous platform containers before upgrading to avoid old port bindings.

EA and Sony bind host ports to 127.0.0.1 by default. Set `UNISPY_PROTOCOLS_HOST_IP` to an assigned IPv4 address for a controlled deployment. MUIS administration (8171), DNAS (18111), PublicAPI (8114) and URS administration (30720) stay on host loopback. Other containers on the shared network can reach those listeners directly, so limit network membership to trusted services. Keep legacy authentication and unverified uploads away from public networks.

| Platform including optional listeners | TCP ports | UDP ports |
| --- | --- | --- |
| ea | 4325, 8099, 8100, 18051, 18056, 18270, 18275, 42127 | 4321–4324, 18056, 18275 |
| sce | 8171, 10058, 10060, 10071, 10075, 10078, 10079, 18111, 31313 | 3657, 10070, 10079 |
| publishers | 8083–8085, 8101, 8102, 8110, 8112–8114 | 5121 |
| matchbot | None | None |
| gamespy-natneg (optional relay) | 30720 | 31000–31031 |

Sony listeners read `CONFIG.sony_computer_entertainment.medius.rsa_n`, `CONFIG.sony_computer_entertainment.medius.rsa_d` and
`CONFIG.sony_computer_entertainment.medius_authentication_server.ps3_hello_file`. For PS3, put the template in the SCE mount
(`UNISPY_PROTOCOLS_SCE_TLS_DIR`) and set the path inside the container, for
example `/run/unispy/sce/hello.bin`. The backend-only directory is inaccessible
to this listener. Keep account configuration and database credentials on the
backend.

For custom listener ports, adjust the corresponding mappings. The EA container selects its assigned IPv4 address for the four Mangler sockets. Client-visible hostnames and ports for FESL, Medius and SVO need to match the network clients use to reach the server.

## Optional relay and presence notifications

Set `CONFIG.common.urs.enabled=true` on gamespy-natneg. This requires a separate `common/credentials/relay/urs.api_token` of at least 32 printable ASCII characters without spaces on the backend and relay. Set `CONFIG.common.urs.advertise_ip` to an IPv4 address reachable by clients. Compose reserves 32 UDP ports by default. The `CONFIG.common.urs.port_start` and `CONFIG.common.urs.port_end` settings control both the published range and the node allocation pool.

Set `CONFIG.common.urs.api_url` on the backend to enable relay allocation. The backend requires HTTPS for a remote control API except on loopback. For an isolated Compose network with trusted containers only, explicitly set `CONFIG.common.urs.allow_private_http=1` and `CONFIG.common.urs.api_url=http://gamespy-natneg:30720`. Keep that HTTP exception disabled on other networks. Leave the URL unset to keep the normal direct path.

For optional BFMC clan notifications, set `CONFIG.gamespy.bfmc.notifications=1` and start the `gamespy-pcm` service. Both the backend and presence service receive the shared `common/credentials/gamespy_pcm/bfmc.signing_key`.

## Upgrading listener keys and stored content

Update the backend and listeners together. The JSON command contracts changed.
For existing publisher databases apply
[`th_asset_encoding.sql`](../common/migrations/th_asset_encoding.sql)
before deploying. Fresh installations already include the column. Existing
packed resources keep their original bytes. Newly published binary MOTDs
are marked for encryption at delivery.

| Frontend | Private settings | Container directory |
| --- | --- | --- |
| EA | `CONFIG.electronic_arts.fesl.login_crypto_private_key_file` and the [Crysis 2 keys and salts](ea/titles.md) | `/run/unispy/ea` |
| SCE | `CONFIG.sony_computer_entertainment.dynamic_network_authentication_system.material_file` | `/run/unispy/sce` |
| Publishers | `CONFIG.bioware.neverwinter_nights_master.creation_key_file` | `/run/unispy/publishers` |

The publisher directory comes from `UNISPY_PROTOCOLS_PUBLISHERS_DIR`
(default `/etc/unispy/protocols/publishers`). Reuse the existing keys
when moving files. Keep the DNAS registry master seed on the backend.

## Private files and protocol setup

The backend receives `UNISPY_PROTOCOLS_BACKEND_DIR` (default `/etc/unispy/protocols/backend`) as a read-only mount at `/run/unispy/backend`. Backend file settings such as `common/credentials/sce/mas.users_file` must reference paths inside the container. Keep backend secrets and login signing keys outside the repository.

For signed GameSpy requests, place the login signing key in the separate `UNISPY_PROTOCOLS_WEB_DIR` directory (default `/etc/unispy/protocols/web`). Set `CONFIG.gamespy.auth.key` to its path under `/run/unispy/web` and `CONFIG.gamespy.auth.public_key` to its matching public PEM under `/run/unispy/backend`. Start the web service as well when clients need to obtain login certificates.

FESL, Blaze and NP use the [shared frontend identity](configuration.md#shared-frontend-tls-identity). FESL defaults to TLS in Compose. Other listener-specific requirements include the Blaze target, Medius key material, DNAS registration and operator-supplied game data.

- [FESL and Theater](ea/sessions.md), [C&C and MatchBot](ea/cnc.md), [Crysis 2 and Blaze](ea/titles.md)
- [Medius](sce/accounts.md), [NP, DNAS and SVO](sce/network.md)
- [NWMaster](publishers/bioware.md), [Tony Hawk and Team17](publishers/content.md), [Direct2Game](publishers/direct2game.md)

Validate a combined configuration without printing expanded secrets using `docker compose -f docker/compose/compose.yml --profile '*' config --quiet`.
