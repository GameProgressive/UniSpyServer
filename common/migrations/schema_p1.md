# PostgreSQL schema P1

Use the same libpq connection settings for all commands. Run from the repository root.

## Upgrade an existing P0 SQL installation

Back up the database and stop backend writers before changing column names.
Apply the migration once as the schema owner, then deploy the matching backend.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/schema_p1.sql
```

The transaction preserves IDs, including the original user IDs in messages.
It fills missing values in fields that now require a value. Orphaned profile
references or a different legacy schema will abort the transaction. Investigate
those rows before retrying. An ORM-created installation using subprofile IDs
for messages requires an explicit identity mapping before this upgrade.

## New installation

Create the unispy role first. The bootstrap creates empty tables without
shipping account credentials or game keys. To populate the game catalog,
supply a trusted local pre-P1 SQL dump to the optional importer (psycopg2).

```sh
psql -X -1 -v ON_ERROR_STOP=1 -f common/UniSpy_pg.sql
python scripts/import_game_catalog.py < /path/to/legacy/UniSpy_pg.sql
```

Only games, grouplist and partner are imported. Run the importer against
empty catalog tables. Keep the source dump private. Do not rerun the P1
migration on a newly initialized database.
