-- Run as the UniSpy database owner after protocol_schemas.sql.
BEGIN;
CREATE TABLE IF NOT EXISTS common.relay_leases (
    owner_id UUID NOT NULL,
    session_id VARCHAR(32) NOT NULL,
    kind VARCHAR NOT NULL,
    ttl_seconds INTEGER NOT NULL CHECK (ttl_seconds BETWEEN 1 AND 86400),
    capacity INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 64),
    participants TEXT[] NOT NULL CHECK (cardinality(participants) <= capacity),
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (owner_id, session_id)
);
CREATE INDEX IF NOT EXISTS relay_leases_expiry ON common.relay_leases (expires_at);
COMMIT;
