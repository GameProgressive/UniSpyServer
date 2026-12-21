# UniSpy {{VERSION}} · Linux amd64

Frontend TLS uses a shared compatibility certificate embedded in the image.

Extract the deployment artifact, then unpack the two matching image artifacts
into the same directory. Run these commands there on a fresh host with
Docker Compose v2, Python 3 and sha256sum.

```sh
sha256sum -c SHA256SUMS
docker load -i unispy-backend-{{VERSION}}.tar.gz
docker load -i unispy-frontend-{{VERSION}}.tar.gz
docker load -i infrastructure.tar.gz
python3 configure.py
cd docker/compose
docker compose up -d --no-build --pull never --wait
docker compose up -d --no-build --pull never gamespy-psp
```

The infrastructure archive contains PostgreSQL 14. Local DNS settings live in common/dns/dns.json.
Keep common/config/ and docker/compose/.env private and preserve both
when upgrading. Do not regenerate passwords for existing volumes.
The default stack starts the backend and PostgreSQL. The last command adds
one GameSpy frontend. Select additional services via Compose profiles.
Configure the credentials and game data needed for your protocols first.
The SQL bootstrap creates the schema without account rows or game keys.
See docs/protocols-compose.md and docs/quic-relay.md for protocol settings.

PostgreSQL loads the packaged service schemas on first startup with an empty data directory. Existing volumes are left unchanged. See [database setup](docs/database.md). Restrict the backend REST API to trusted frontends.
