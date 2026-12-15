-- One-time additive upgrade for databases with protocol_schemas.sql applied.
-- psql resolves the service files relative to this script.
\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
    IF to_regclass('common.partner_issuers') IS NULL
       OR to_regclass('gamespy.partner_profiles') IS NULL THEN
        RAISE EXCEPTION 'Apply protocol_schemas.sql before installing DWC';
    END IF;
END $$;

CREATE SCHEMA dwc;
\ir dwc/nas.sql
\ir dwc/gamestats2.sql
\ir dwc/dls1.sql
\ir dwc/wapp.sql
\ir dwc/wc24.sql
\ir dwc/mkw.sql
\ir dwc/gts.sql
\ir dwc/terminal.sql
COMMIT;
