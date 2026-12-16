-- New database only. Resolve files relative to this script.
\set ON_ERROR_STOP on
\ir UniSpy_pg.sql
\ir migrations/protocol_schemas.sql
\ir migrations/relay_leases.sql
\ir migrations/temporary_state.sql
\ir migrations/dwc.sql
\ir migrations/ea.sql
\ir migrations/sce.sql
\ir migrations/publishers.sql
\ir migrations/chat.sql
