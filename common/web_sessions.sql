-- Apply once to an existing UniSpy database before deploying the WebServices changes.
BEGIN;
CREATE TABLE IF NOT EXISTS unispy.web_sessions (
    digest text PRIMARY KEY, game_id integer NOT NULL, profile_id integer NOT NULL,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '1 day'
);
CREATE INDEX IF NOT EXISTS web_session_expiry ON unispy.web_sessions(expires_at);
ALTER TABLE unispy.sakestorage
    ADD COLUMN IF NOT EXISTS game_id integer,
    ADD COLUMN IF NOT EXISTS owner_id integer,
    ADD COLUMN IF NOT EXISTS lock_digest text,
    ADD COLUMN IF NOT EXISTS lock_until timestamptz;
CREATE INDEX IF NOT EXISTS sake_owner ON unispy.sakestorage(game_id, table_id, owner_id);
CREATE TABLE IF NOT EXISTS unispy.atlas_sessions (
    id uuid PRIMARY KEY, game_id integer NOT NULL, host_id integer NOT NULL,
    host_connection uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS unispy.atlas_connections (
    id uuid PRIMARY KEY, session_id uuid NOT NULL REFERENCES unispy.atlas_sessions(id),
    profile_id integer NOT NULL, snapshot bytea, submitted_at timestamptz,
    UNIQUE(session_id, profile_id)
);
COMMIT;
