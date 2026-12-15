CREATE TABLE dwc.mkw_regions (
    game_id bigint NOT NULL,
    region_id bigint NOT NULL,
    region_name text NOT NULL,
    PRIMARY KEY (game_id, region_id)
);
CREATE TABLE dwc.mkw_contests (
    game_id bigint NOT NULL,
    region_id bigint NOT NULL,
    course_id bigint NOT NULL,
    contest_message text NOT NULL,
    special_message text NOT NULL,
    ghosts jsonb NOT NULL,
    PRIMARY KEY (game_id, region_id, course_id)
);
CREATE TABLE dwc.mkw_rankings (
    game_id bigint NOT NULL,
    region_id bigint NOT NULL,
    course_id bigint NOT NULL,
    event_id bigint NOT NULL DEFAULT 0,
    profile_id bigint NOT NULL,
    time_ms bigint NOT NULL CHECK (time_ms > 0),
    user_data bytea NOT NULL CHECK (octet_length(user_data)=80),
    ghost_file bigint,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (game_id, region_id, course_id, event_id, profile_id)
);
CREATE INDEX mkw_standings ON dwc.mkw_rankings
    (game_id, region_id, course_id, event_id, time_ms, updated_at, profile_id);

CREATE TABLE dwc.mkw_competitions (
    game_id bigint NOT NULL,
    competition_id integer NOT NULL CHECK (competition_id BETWEEN 1 AND 49),
    rkc_payload bytea NOT NULL CHECK (octet_length(rkc_payload) BETWEEN 80 AND 20480),
    rkc_source text NOT NULL,
    max_time_ms integer NOT NULL,
    PRIMARY KEY (game_id, competition_id)
);
CREATE TABLE dwc.mkw_localizations (
    game_id bigint NOT NULL,
    competition_id integer NOT NULL,
    region text NOT NULL,
    language text NOT NULL,
    details jsonb NOT NULL,
    PRIMARY KEY (game_id, competition_id, region, language),
    FOREIGN KEY (game_id, competition_id) REFERENCES dwc.mkw_competitions
);
CREATE TABLE dwc.mkw_active (
    game_id bigint NOT NULL,
    competition_id integer NOT NULL,
    region text NOT NULL,
    language text NOT NULL,
    course_id integer NOT NULL CHECK (course_id BETWEEN 32 AND 65535),
    event_id integer NOT NULL CHECK (event_id BETWEEN 1 AND 2147483584),
    active_from bigint NOT NULL,
    active_until bigint CHECK (active_until > active_from),
    PRIMARY KEY (game_id, region, language),
    FOREIGN KEY (game_id, competition_id, region, language) REFERENCES dwc.mkw_localizations
);
CREATE TABLE dwc.mkw_downloads (
    game_id bigint NOT NULL,
    file_name text NOT NULL,
    payload bytea NOT NULL CHECK (octet_length(payload) BETWEEN 1 AND 8388608),
    content_type text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (game_id, file_name)
);
