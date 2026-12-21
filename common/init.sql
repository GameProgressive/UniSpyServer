-- Run once with psql against an empty PostgreSQL database.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL client_encoding = 'UTF8';
SET LOCAL standard_conforming_strings = on;
SET LOCAL search_path = pg_catalog;

\ir database/common.sql
\ir database/gamespy.sql
\ir database/electronic_art.sql
\ir database/nintendo_wifi_connection.sql
\ir database/sony_computer_entertainment.sql
\ir database/activision.sql
\ir database/bioware.sql
\ir database/team17.sql
\ir database/public_api.sql
\ir database/relationships.sql

COMMIT;
