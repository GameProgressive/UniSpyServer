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

## Test data

CI loads [test_data.sql](../common/test_data/test_data.sql) after initialization.
For local testing, run the following once on an empty disposable database
without the optional game catalog.

```sh
psql -X -U unispy -d unispy_test -f common/init.sql -f common/test_data/test_data.sql
```

This adds the GameSpy SDK game `gmtest` and sample Activision and Team17
welcome messages. Compose initialization and offline releases omit these rows.

## Optional GameSpy catalog

The source checkout includes a separate catalog for games, groups and
partners. It contains no user accounts. Load it once into empty catalog
tables if needed. The offline release omits this file.

```sh
psql -X -U unispy -d unispy -f common/game_catalog.sql
```

## Existing deployments

Back up the original database. To deploy a changed schema, create a
separate empty database or select a new Compose volume with
`UNISPY_POSTGRES_VOLUME`. Import compatible application data separately.
Keep the original volume until the new deployment is ready. Running the
bootstrap against an existing installation will fail on existing objects.
