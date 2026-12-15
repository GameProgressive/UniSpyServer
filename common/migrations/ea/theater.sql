-- Ownership is the frontend-generated connection identifier, never the PID.
CREATE TABLE ea.theater_games (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner text NOT NULL,
    fields jsonb NOT NULL CHECK (jsonb_typeof(fields) = 'object'),
    expires_at timestamptz NOT NULL
);
CREATE INDEX theater_game_owner ON ea.theater_games(owner);
CREATE INDEX theater_game_expiry ON ea.theater_games(expires_at);
CREATE TABLE ea.theater_players (
    game_id bigint NOT NULL REFERENCES ea.theater_games ON DELETE CASCADE,
    pid text NOT NULL CHECK (octet_length(pid) BETWEEN 1 AND 256),
    owner text NOT NULL,
    fields jsonb NOT NULL CHECK (jsonb_typeof(fields) = 'object'),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY(game_id, pid)
);
CREATE INDEX theater_player_owner ON ea.theater_players(owner);
CREATE INDEX theater_player_expiry ON ea.theater_players(expires_at);
