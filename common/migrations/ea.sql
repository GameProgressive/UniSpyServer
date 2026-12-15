-- One-time EA upgrade after the partner registry.
\set ON_ERROR_STOP on
BEGIN;
CREATE SCHEMA ea;
\ir ea/fesl.sql
\ir ea/theater.sql
\ir ea/cnc.sql
\ir ea/crysis2.sql
COMMIT;
