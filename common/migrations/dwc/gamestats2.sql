-- DWC GameStats2 keys are provisioned separately, never installed by default.
CREATE TABLE dwc.gamestats2_titles (
    gamename text PRIMARY KEY CHECK (gamename ~ '^[A-Za-z0-9_-]+$'),
    ranking_key varchar(52) NOT NULL CHECK (
        octet_length(ranking_key) = 52 AND
        right(ranking_key, 32) ~ '^[0-9A-Fa-f]{32}$' AND
        substring(ranking_key FROM 37 FOR 8) <> '00000000'
    ),
    enabled boolean NOT NULL DEFAULT true,
    updated_at bigint NOT NULL DEFAULT extract(epoch FROM now())::bigint
);
CREATE UNIQUE INDEX gamestats2_titles_name ON dwc.gamestats2_titles (lower(gamename));

-- The runtime also accepts titles from the environment.
CREATE TABLE dwc.gamestats2_challenges (
    title text NOT NULL,
    endpoint text NOT NULL,
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    expected_hash char(40) NOT NULL,
    expires_at bigint NOT NULL,
    PRIMARY KEY (title, endpoint, pid)
);
CREATE INDEX gamestats2_challenges_expiry ON dwc.gamestats2_challenges (expires_at);

CREATE TABLE dwc.gamestats2_bans (
    title text NOT NULL,
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    region_mask bigint NOT NULL CHECK (region_mask BETWEEN 1 AND 4294967295),
    reason text,
    updated_at bigint NOT NULL DEFAULT extract(epoch FROM now())::bigint,
    PRIMARY KEY (title, pid, region_mask)
);

CREATE TABLE dwc.gamestats2_rankings (
    title text NOT NULL,
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    category integer NOT NULL CHECK (category BETWEEN 0 AND 1000),
    region bigint NOT NULL CHECK (region BETWEEN 1 AND 4294967295),
    score integer NOT NULL,
    data bytea NOT NULL CHECK (octet_length(data) <= 764),
    updated_at bigint NOT NULL,
    PRIMARY KEY (title, pid, category)
);
CREATE INDEX gamestats2_rankings_score_asc ON dwc.gamestats2_rankings (title, category, score, pid);
CREATE INDEX gamestats2_rankings_score_desc ON dwc.gamestats2_rankings (title, category, score DESC, pid);
CREATE INDEX gamestats2_rankings_updated ON dwc.gamestats2_rankings (title, category, updated_at DESC);
