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

In a source checkout, edit `DEFAULT_SQL` and `TEST_SQL` in
`common/data/<service>.py` for GameSpy, Activision or Team17. For a new
service, register its module in `common/data/__main__.py` and append the
marker `-- Generated service data from common/data/<service>.py` at the
end of the corresponding schema file. Regenerate and commit the SQL with

```sh
python common/data --write-defaults
```

This replaces only the generated tail of each service file. Docker and
offline packages use the generated defaults directly without Python.

## Test data

CI loads the combined test fixtures after initialization. To do this
locally from a source checkout, use an empty disposable database.

```sh
python common/data --test-data | psql -X -U unispy -d unispy_test -f common/init.sql -f -
```

GameSpy fixtures restore the accounts `spyguy`, `gptestc1`, `gptestc2`
and `gptestc3` with their original profiles and subprofiles. Login creates
fresh sessions. Activision and Team17 fixtures add sample welcome messages.
Compose initialization and offline releases omit these fixtures.

## GameSpy catalog

`common/database/gamespy.sql` includes games, groups and partners. Every
fresh installation loads the catalog, including the SDK game `gmtest`,
in the same transaction as the schema. It contains no user accounts.

## Existing deployments

Back up the original database. To deploy a changed schema, create a
separate empty database or select a new Compose volume with
`UNISPY_POSTGRES_VOLUME`. Import compatible application data separately.
Keep the original volume until the new deployment is ready. Running the
bootstrap against an existing installation will fail on existing objects.
