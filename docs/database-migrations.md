# Database upgrades

Every backend release carries a numbered SQL sequence. The current sequence ends
at 0009 (shared chat). The application version is separate. PostgreSQL stores
the applied versions in `common.schema_migrations`. All protocols share that
history because their tables and foreign keys span schemas.

## Deploy

1. Back up the application database, verify the restore procedure and stop old
   workers. The migration lock serializes upgraders, but does not pause game
   traffic or make old workers compatible with moved tables.
2. Use the existing PostgreSQL volume, database and credentials. A new database
   needs the UniSpy owner role `unispy`. The migrator needs permission to create
   schemas and alter the existing objects. If the runtime role is restricted,
   migrate as the owner first and grant it access to application tables,
   sequences, schemas and SELECT on the history table.
3. From `docker/compose`, run `docker compose up -d --build --wait`.
   PostgreSQL must become healthy before the one-shot migrate service runs.
   The backend starts after exit code zero and checks the release again.
   Offline packages use `docker compose up -d --no-build --pull never --wait`.
   Inspect failures with `docker compose logs migrate`.
4. Check `docker compose exec backends python -m backends.library.database.migrate check`.
   The standalone FastAPI backend runs the same upgrade on startup.
   The database-only Compose file starts PostgreSQL without applying SQL.

The initial migration installs schema and protocol defaults only. It never
imports the account, catalog or key COPY sections of UniSpy_pg.sql.
Provision the required game catalog and secrets separately. Do not replay
common/init.sql, a data dump or old one-time migrations on a managed database.

## Inspect or upgrade from source

Install the backend requirements and run from the repository root.
The default connection comes from common/config/backend.json. Add `--libpq`
to use the PostgreSQL client's PGHOST, PGPORT, PGDATABASE, PGUSER and
credential settings instead. Do not pass passwords in command arguments.

```sh
python scripts/database/migrate.py status
python scripts/database/migrate.py upgrade --dry-run
python scripts/database/migrate.py upgrade
python scripts/database/migrate.py check
```

Status and dry-run use read-only transactions. They report the planned
operations without executing DDL. Check fails if a migration is outstanding.
Use `--app-version` to override the application label for a manual upgrade.

```sql
SELECT version, name, baseline, app_version, applied_at, execution_ms, checksum
FROM common.schema_migrations ORDER BY version;
```

## First upgrade of an existing database

For unversioned databases, the runner matches the legacy table groups in
`common/migrations/legacy.json`. The signatures record column names, types,
NOT NULL (!) and primary-key positions (#). Complete groups receive a baseline
row without replaying their SQL. Missing groups run in order, including
deployments where relay tables predate the publisher tables. The runner
recognizes the legacy SQL P0 column names, P1, the GameSpy schema split,
the missing snapshot and TH asset encoding patches, and moved chat tables.
A custom ORM database using subprofile IDs for messages needs an explicit
identity mapping before conversion. Do not run automatic P0 conversion on it.

A conflicting schema, incomplete table group, changed checksum, gap or newer
database version stops startup. Inspect the named object and restore the
corresponding released files or reconcile the schema on a copy. Never delete
history to bypass checks. The first ten versions are the adoption boundary.
Future releases use the recorded sequence. Baseline detection does not prove
that every historical trigger, foreign key or data value is valid.

## Upgrading shared chat to 0010

Stop old frontend and backend workers before upgrading. Back up the database,
run the normal upgrade and check commands, then start matching builds together.
Version 0010 renames the chat cache columns in place. The existing directory
views, foreign keys and membership IDs remain valid. Channel and member modes
are JSON arrays of semantic names. Passwords and limits stay in their original
columns. Unknown channel extensions are retained without advertising them.

The membership role is owner for creators with operator rights, operator for
other operators and member otherwise. This preserves revoked privileges.
The channel creator name remains on the room. A positive voice flag becomes
the voice member mode. No GameSpy packet needs to change during the upgrade.

## Add a release migration

Append the next contiguous file, for example
`common/migrations/versions/0011_add_room_metadata.sql`. Use schema-qualified
objects and transactional SQL. Keep released files and all recursively included
SQL immutable. The SHA-256 digest covers expanded SQL with normalized newlines.
Only relative `\ir` includes inside common/migrations and the legacy
`\set ON_ERROR_STOP on` directive are supported. Do not add transaction
commands, COPY FROM STDIN or operations requiring autocommit.

One transaction holds a PostgreSQL advisory lock during inspection, adoption,
all pending DDL and history writes. On failure the whole pending batch rolls
back. Fix the pending script or deployment and rerun. There is no automatic
downgrade. Restore a backup to reverse an already committed incompatible change.
The CI unit job runs migration tests against disposable loopback databases
before preparing its normal fixtures.
