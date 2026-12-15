-- Run once on existing installations before enabling GameStats snapshots.
CREATE TABLE IF NOT EXISTS unispy.game_status_snapshot (
    id serial PRIMARY KEY,
    connection_id integer NOT NULL,
    session_key text NOT NULL,
    game_name text NOT NULL,
    game_data jsonb NOT NULL,
    update_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS snapshot_stream_game
    ON unispy.game_status_snapshot ((game_data->>'stream'), game_name, session_key, connection_id);
