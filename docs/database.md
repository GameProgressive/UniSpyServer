# PostgreSQL initialization

Use an empty UTF-8 PostgreSQL database. From the repository root, run the
following as the database owner with permission to create schemas.

```sh
psql -X -U unispy -d unispy -f common/init.sql
```

The [entry point](../common/init.sql) creates all services in a single
transaction. It stops on the first error. PostgreSQL Compose runs this
file when it initializes a fresh data directory. Restarting the backend
does not change an existing database.

## Service files

Each file in `common/database/` defines the current tables, sequences,
indexes, views and service defaults for one PostgreSQL schema.

| SQL file | PostgreSQL schema |
| --- | --- |
| common.sql | common |
| gamespy.sql | gamespy |
| electronic_art.sql | ea |
| nintendo_wifi_connection.sql | dwc |
| sony_computer_entertainment.sql | sce |
| activision.sql | activision |
| bioware.sql | bioware |
| team17.sql | team17 |
| public_api.sql | public_api |

GameSpy must exist before the public API views. The final file
`relationships.sql` adds foreign keys between services, including the
references in both directions between common and GameSpy. Always use
the entry point for a complete installation.

## Service data

Edit default data directly in `common/database/<service>.sql`. Docker and
offline packages load these files through `common/init.sql`.

## Test data

Only disposable fixtures belong in `common/data/<service>.py`. CI loads
them after initialization. To do this locally, use the project Python
environment with psycopg 3 installed and an empty disposable database.

```sh
export PGUSER=unispy PGDATABASE=unispy_test
psql -X -f common/init.sql
python common/data --test-data
```

The loader uses the PostgreSQL connection environment and writes all
fixtures directly in one transaction.

GameSpy fixtures restore the accounts `spyguy`, `gptestc1`, `gptestc2`
and `gptestc3` with their original profiles and subprofiles. Login creates
fresh sessions. Activision and Team17 fixtures add sample welcome messages.
Compose initialization and offline releases omit these fixtures.

## GameSpy catalog

`common/database/gamespy.sql` includes games, groups and partners. Every
fresh installation loads the catalog, including the SDK game `gmtest`,
in the same transaction as the schema. It contains no user accounts.

## Account storage

The current service schemas use opaque account grants and encrypted copies.
Old password, proof and challenge rows are incompatible. Reprovision accounts
using [the frontend conversion tools](configuration.md#offline-conversion-on-the-player-device).
The four GameSpy test accounts use the same credentials as before.

## Existing deployments

Back up the original database. To deploy a changed schema, create a
separate empty database or select a new Compose volume with
`UNISPY_POSTGRES_VOLUME`. Import compatible application data separately.
Keep the original volume until the new deployment is ready. Running the
bootstrap against an existing installation will fail on existing objects.
