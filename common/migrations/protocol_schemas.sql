-- One-time upgrade from the legacy or split schema. Stop backend writers first.
-- Keep this script self-contained for the PostgreSQL Compose init mount.
BEGIN;
SET LOCAL lock_timeout = '10s';

DO $migration$
BEGIN
    IF to_regnamespace('unispy') IS NOT NULL THEN
        ALTER SCHEMA unispy RENAME TO gamespy;
        CREATE SCHEMA common AUTHORIZATION unispy;
        ALTER TABLE gamespy.frontend_info SET SCHEMA common;
        ALTER TABLE common.frontend_info
            ADD COLUMN protocol varchar(32) NOT NULL DEFAULT 'gamespy',
            ADD CONSTRAINT frontend_protocol_format
                CHECK (protocol ~ '^[a-z][a-z0-9_]{0,31}$'),
            ADD CONSTRAINT frontend_identity UNIQUE (protocol, server_id, server_name);
    ELSIF to_regclass('common.frontend_info') IS NULL
        OR to_regclass('gamespy.games') IS NULL THEN
        RAISE EXCEPTION 'Expected the legacy unispy schema or the split common and gamespy schemas';
    END IF;
END
$migration$;

-- Provision (product_id, cd_key) only in the
-- private database. A product_id of -1 is an explicitly shared catalog entry.
-- The SDK's challenge response requires the original key on the backend.
CREATE TABLE gamespy.gcd_keys (
    id serial PRIMARY KEY,
    product_id bigint NOT NULL CHECK (product_id BETWEEN -1 AND 4294967295),
    cd_key text NOT NULL CHECK (cd_key <> ''),
    key_hash varchar(32) GENERATED ALWAYS AS (md5(cd_key)) STORED NOT NULL,
    enabled boolean NOT NULL DEFAULT true,
    UNIQUE (product_id, key_hash)
);

CREATE TABLE gamespy.gcd_key_sessions (
    key_id integer NOT NULL REFERENCES gamespy.gcd_keys(id) ON DELETE CASCADE,
    product_id bigint NOT NULL,
    owner_ip varchar(15) NOT NULL,
    owner_port integer NOT NULL,
    user_ip bigint NOT NULL,
    session_key bigint NOT NULL,
    expires_at timestamptz NOT NULL,
    challenge_id bigint UNIQUE,
    frontend_id uuid,
    pending_until timestamptz,
    pending json,
    PRIMARY KEY (key_id, product_id)
);
CREATE INDEX gcd_owner ON gamespy.gcd_key_sessions (owner_ip, owner_port);
CREATE INDEX gcd_expiry ON gamespy.gcd_key_sessions (expires_at);
CREATE INDEX gcd_pending ON gamespy.gcd_key_sessions (frontend_id, pending_until);

-- SAKE records are private by default.
CREATE TABLE gamespy.sake_table_policies (
    game_id integer NOT NULL REFERENCES gamespy.games(game_id) ON DELETE CASCADE,
    table_id varchar NOT NULL,
    limit_per_owner integer NOT NULL DEFAULT 0 CHECK (limit_per_owner >= 0),
    public_read boolean NOT NULL DEFAULT false,
    rateable boolean NOT NULL DEFAULT true,
    allow_create boolean NOT NULL DEFAULT true,
    owner_update boolean NOT NULL DEFAULT true,
    owner_delete boolean NOT NULL DEFAULT true,
    PRIMARY KEY (game_id, table_id)
);
CREATE TABLE gamespy.sake_ratings (
    record_id integer NOT NULL REFERENCES gamespy.sakestorage(id) ON DELETE CASCADE,
    profile_id integer NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    rating smallint NOT NULL CHECK (rating BETWEEN 0 AND 255),
    PRIMARY KEY (record_id, profile_id)
);

-- SAKE files use generated, immutable SDK identifiers, never filesystem paths.
CREATE TABLE gamespy.sake_files (
    id serial PRIMARY KEY,
    game_id integer NOT NULL REFERENCES gamespy.games (game_id),
    owner_id integer NOT NULL REFERENCES gamespy.profiles (id),
    file_name varchar(255),
    media_type varchar(127) NOT NULL,
    payload bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sake_files_owner ON gamespy.sake_files (game_id, owner_id);

CREATE TABLE gamespy.atlas_statistics (
    game_id integer NOT NULL,
    version bigint NOT NULL,
    category varchar(16) NOT NULL,
    scope varchar(8) NOT NULL,
    owner_id bigint NOT NULL,
    played bigint NOT NULL DEFAULT 0,
    wins bigint NOT NULL DEFAULT 0,
    losses bigint NOT NULL DEFAULT 0,
    draws bigint NOT NULL DEFAULT 0,
    disconnects bigint NOT NULL DEFAULT 0,
    desyncs bigint NOT NULL DEFAULT 0,
    rating integer NOT NULL DEFAULT 1000,
    PRIMARY KEY (game_id, version, category, scope, owner_id)
);

-- Optional bindings for title-specific SOAP query IDs. Unbound UUIDs are rejected.
CREATE TABLE gamespy.atlas_stat_queries (
    game_id integer NOT NULL,
    version bigint NOT NULL,
    query_id uuid NOT NULL,
    scope varchar(8) NOT NULL CHECK (scope IN ('Game', 'Player', 'Team')),
    category varchar(16) NOT NULL CHECK (category IN ('Overall', 'Ranked_1v1', 'Ranked_2v2')),
    PRIMARY KEY (game_id, version, query_id)
);

CREATE TABLE gamespy.stats_processors (
    game_name text PRIMARY KEY,
    package text NOT NULL CHECK (package IN ('st_highscore', 'st_rank', 'thug', 'thug2')),
    enabled boolean NOT NULL DEFAULT true
);
CREATE TABLE gamespy.stats_scores (
    game_name text NOT NULL REFERENCES gamespy.stats_processors(game_name) ON DELETE CASCADE,
    category integer NOT NULL,
    profile_id integer NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    values_json jsonb NOT NULL,
    PRIMARY KEY (game_name, category, profile_id)
);
INSERT INTO gamespy.stats_processors(game_name, package) VALUES
    ('st_highscore','st_highscore'), ('st_rank','st_rank'),
    ('thugpc','thug'), ('thug2pc','thug2');

COMMIT;
