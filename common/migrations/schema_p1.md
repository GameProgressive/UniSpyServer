> Current releases use the [automatic database migrator](../../docs/database-migrations.md).
> The manual procedures below document historical releases. Do not replay them
> against a versioned database.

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

## Split protocol schemas after P1

Keep the database name and connection URL unchanged. Stop backend writers and
back up existing P1 databases. Apply this **once**, without reloading seed data.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/protocol_schemas.sql
```

The migration renames the legacy unispy schema to gamespy and moves
frontend_info into common. Existing registrations get protocol gamespy.
Check for duplicate server_id and server_name pairs before upgrading.
Duplicates or existing destination schemas abort the transaction without
deleting registrations. Review conflicting entries before retrying.
Deploy the matching backend after migration. A separate runtime role needs
USAGE on both schemas and the appropriate table and sequence privileges.

Registration, heartbeat and unregister accept an optional protocol field
(default gamespy). Use lowercase identifiers such as dwc or ea. POST /services
includes protocol. PostgreSQL tracks heartbeat freshness per protocol. Rows without
an owner appear offline until the next registration or first heartbeat.

## Existing split schemas and GameSpy deployments

Run the updated protocol_schemas.sql once on an existing split database, including
a database that already has the GameSpy service tables. It recognizes the nine
GameSpy service tables as a group and preserves existing registrations and
scores. The migration adds instance ownership and the
[partner registry](../../docs/partner-auth.md). Existing Docker volumes need
this upgrade. A database with common.partner_issuers already has this version.
Do not rerun it on such a database.

## New installation

Create the unispy role first, then use the following entry point from the project root.

```sh
psql -X -f common/init.sql
```

The script loads the populated P1 baseline UniSpy_pg.sql and applies the
schema split, GameSpy services and the partner registry. Docker Compose runs the same
files in order on first startup only. Do not rerun the catalog importer or migration on this database.

## Nintendo DWC upgrade

For an existing installation with the partner registry and no dwc schema,
apply [the additive DWC migration](dwc.sql) once using psql. Keep the
adjacent dwc directory with the migration. New installations using
common/init.sql already include it. For new Compose volumes use the
[DWC initialization overlay](../../docs/dwc/README.md#compose).

## EA, Sony and publisher upgrades

After DWC, apply [ea.sql](ea.sql), [sce.sql](sce.sql) and
[publishers.sql](publishers.sql) in order. Each file runs one transaction
and uses relative includes. Apply each once. Fresh databases created with
`common/init.sql` include them. See [protocol setup](../../docs/protocols.md)
and [Compose overlays](../../docs/protocols-compose.md).

## Relay leases

For existing split databases, run the following as the database owner before
upgrading all backend instances. New databases include it through init.sql.

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/relay_leases.sql
```

Grant SELECT, INSERT, UPDATE and DELETE on common.relay_leases if the
application uses a separate role. Drain existing relay rooms first. Legacy
leases are transient and do not migrate. Restart listeners after upgrading
all workers so they allocate new rooms against the same PostgreSQL database.

## Shared chat storage

On an existing database, back up the database and stop all backend workers.
Apply the SCE and publisher migrations first if missing. Then run as the
database owner with the application database selected:

```sh
psql -X -v ON_ERROR_STOP=1 -f common/migrations/chat.sql
```

The transaction moves the three PeerChat cache tables, the two MLS lobby
tables and the Arcade ChatClub directory to common. It preserves existing
rows, indexes, owned sequences and foreign keys. A rerun accepts tables
already moved, but fails on duplicate or missing tables. Resolve conflicting
copies before retrying. Check USAGE on common, table and sequence privileges
for the backend role, then deploy all workers together. Older workers refer
to the original schema names. New databases include this step in common/init.sql.
