-- New database only. Resolve both files relative to this script.
\set ON_ERROR_STOP on
\ir UniSpy_pg.sql
\ir migrations/protocol_schemas.sql
