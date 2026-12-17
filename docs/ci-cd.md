# UniSpy CI

The workflow runs on pull requests, selected branch pushes (including develop and ci/**), version tags and manual dispatch. Successful pushes and manual runs produce four downloadable artifacts for 14 days. Pull requests only produce the combined test report. The workflow does not push to a registry or deploy to a remote host.

## Offline artifacts

Version tags such as `v1.2.3` supply the exact Docker tag. Other runs use the frontend version and the first twelve commit characters, for example `v0.46-0123456789ab`. All artifacts in one run use the same version.

| Artifact | Contents |
| --- | --- |
| `unispy-backend-<version>` | Docker save archive of the Linux amd64 backend and Core |
| `unispy-frontend-<version>` | Docker save archive of the Linux amd64 frontends and Core |
| `unispy-deployment-<version>` | Versioned Compose files, PostgreSQL images, schema, migrations, config generator, checksums and instructions |
| `unispy-reports-<version>` | Unit, direct, relay, auto, mixed and restart results in separate folders |

Extract all three deployment ZIPs into one directory. Follow the included README to verify SHA256SUMS, load the images and initialize local credentials. Preserve existing credentials for upgrades. The deployment archive excludes COPY rows, including game keys and user records. Supply your own game data. Optional DNS service images and protocol-specific secrets must be provisioned separately.

The packaging job reloads the exported service images, checks package isolation and starts a backend and GameSpy presence search frontend with builds and pulls disabled. Source-based Compose still builds the combined image.

## Python checks

Select the Python 3.12 environment with the CI dependencies in VS Code. Pylance and the Pyright CLI use the repository pyrightconfig.json. CI compares errors against the PR base or previous push using the same interpreter and settings. Moving a line alone does not count as a new error. Changing a line with an existing error can require fixing it. Ruff runs only as a formatter and blocks newly unformatted files. Existing unformatted files remain exempt until formatted.

    python -m pip install -r scripts/ci/requirements.txt
    python -m compileall -q src scripts/ci
    python scripts/ci/quality.py origin/develop

## Isolated tests

Use a fresh Linux environment per mode, with PostgreSQL 16 (empty unispy_ci database owned by unispy), psql, curl, OpenSSL and GCC. Set PGPASSWORD for the disposable database. Never use a shared database or PostgreSQL instance. The bootstrap strips COPY data and creates a synthetic game. The test runner creates temporary credentials and removes them on exit.

    bash scripts/ci/test.sh unit
    git clone https://github.com/GameProgressive/UniSpySDK.git sdk
    git -C sdk checkout f1b5b2673720e7b994277996632c2338579be0db
    bash scripts/ci/test.sh relay sdk

Reset both services between commands. The unit job runs frontend, backend and integration suites in separate processes. The direct, relay, auto and mixed jobs start the backend and frontend, run the headless SDK and check three Chat nickname cases. Auto requires both players to receive game data over a direct QUIC path. Mixed checks relay fallback.

Download reports from the Actions run within 14 days. The unit directory includes JUnit XML and HTML/XML coverage. Live directories include test markers. Temporary keys are excluded.

The isolated restart job simulates an abrupt backend failure after both SDK peers exchange small and large datagrams. It starts a new backend with the same keys and requires both peers to repeat the exchange on their existing sockets. This checks recovery after process loss, not graceful shutdown.

The pinned SDK leaves ReportPacket.porttype uninitialized in SendReportPacket. The CI build uses GCC automatic zero initialization for the pair probe so that the field consistently selects GP. The SDK source is unchanged. Remove this workaround once the pinned SDK initializes the packet explicitly.


The pinned SAKE probe supplies a placeholder ticket. The Python test harness
prepares a temporary copy of the SDK test client that logs into GP and uses
the live ticket for its SAKE requests. The SDK checkout stays unchanged.
The live jobs wait for the eleven GameSpy services, including CDKey.
The direct job keeps WebServices on HTTP port 18080 for the SDK. A second
WebServices listener uses a distinct UUID and serves HTTPS on port 18443.
CI checks both registrations, requests the same resource on each port,
verifies the shared frontend certificate and checks graceful unregistration. Unit tests generate their own legacy test credentials.

The direct job also starts all twelve [DWC listeners](dwc/README.md) on
loopback alongside the other protocol listeners. The Python client in
scripts/ci/dwc_live.py checks the NAS-to-GameSpy handshake, date-based
downloads, HTTP caching, Wii mail, RaceService SOAP, ranking and Pokémon
challenges, validation, terminal framing and shutdown. The test generates
temporary service credentials. No retail title key or console is required.

The direct job adds 33 [optional protocol listeners](protocols.md) plus
the URS control API. It checks all 58 registrations and verifies that
shutdown releases them. `scripts/ci/protocols_live.py` opens real TCP,
UDP, TLS and HTTP connections, including two Theater peers, split and
coalesced frames, four Mangler ports, chunked telemetry, Medius hello,
NP and SVO, legacy publisher routes and website events. Unit tests cover
private control admission, catalogues, disposable signing keys, session
ownership and relay data transfer.

## Wiki publishing

The independent [Publish Wiki workflow](../.github/workflows/wiki.yml) publishes documentation changes from develop. See the [publishing guide](../scripts/wiki/README.md) for preview and recovery steps.
