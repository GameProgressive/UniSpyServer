-- One-time extra GameSpy services and publisher-specific schemas.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL lock_timeout = '10s';
CREATE SCHEMA bioware;
CREATE SCHEMA team17;
CREATE SCHEMA activision;
CREATE SCHEMA public_api;
\ir publishers/pt.sql
\ir publishers/arcade.sql
\ir publishers/brigades.sql
\ir publishers/bfmc.sql
\ir publishers/account_web.sql
\ir publishers/direct2game.sql
\ir publishers/bioware.sql
\ir publishers/team17.sql
\ir publishers/activision.sql
\ir publishers/public_api.sql
COMMIT;
