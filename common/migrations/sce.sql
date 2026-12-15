-- Shared Sony session, world and network storage.
\set ON_ERROR_STOP on
BEGIN;
CREATE SCHEMA sce;
\ir sce/medius.sql
\ir sce/world.sql
\ir sce/network.sql
COMMIT;
