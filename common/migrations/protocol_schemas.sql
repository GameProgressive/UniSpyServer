-- One-time upgrade from P1. Stop backend writers before running this file.
-- A naming conflict or duplicate registration rolls the transaction back.
BEGIN;
SET LOCAL lock_timeout = '10s';

ALTER SCHEMA unispy RENAME TO gamespy;
CREATE SCHEMA common AUTHORIZATION unispy;
ALTER TABLE gamespy.frontend_info SET SCHEMA common;
ALTER TABLE common.frontend_info
    ADD COLUMN protocol varchar(32) NOT NULL DEFAULT 'gamespy',
    ADD CONSTRAINT frontend_protocol_format
        CHECK (protocol ~ '^[a-z][a-z0-9_]{0,31}$'),
    ADD CONSTRAINT frontend_identity UNIQUE (protocol, server_id, server_name);

COMMIT;
