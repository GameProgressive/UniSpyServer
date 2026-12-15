-- Game Sync sessions are injected by an authenticated issuer, never by a game client.
CREATE TABLE dwc.pkmn_gamesync_sessions (
    token_digest bytea PRIMARY KEY CHECK (octet_length(token_digest) = 32),
    owner_id text NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE INDEX pkmn_gamesync_sessions_expiry ON dwc.pkmn_gamesync_sessions (expires_at);

CREATE TABLE dwc.pkmn_gamesync_players (
    gsid text PRIMARY KEY CHECK (length(gsid) = 10),
    owner_id text NOT NULL,
    status smallint NOT NULL CHECK (status BETWEEN 0 AND 3),
    rom_code integer,
    language_code integer,
    dream_world integer NOT NULL DEFAULT 1,
    uploaded_save bytea,
    download_payload bytea,
    memory_link_payload bytea,
    sleepy_bitlist bytea CHECK (octet_length(sleepy_bitlist) = 128),
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE dwc.pkmn_plaza_profiles (
    pid bigint PRIMARY KEY CHECK (pid BETWEEN 0 AND 4294967295),
    data bytea NOT NULL CHECK (octet_length(data)=164)
);

CREATE TABLE dwc.pkmn_plaza_runtime (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    schedule bytea NOT NULL,
    vip bytea NOT NULL,
    questionnaire bytea NOT NULL CHECK (octet_length(questionnaire)=728)
);

CREATE TABLE dwc.pkmn_plaza_submissions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pid integer NOT NULL,
    request_context bytea NOT NULL CHECK (octet_length(request_context)=16),
    serial integer NOT NULL, question integer NOT NULL, answer integer NOT NULL,
    ot bigint NOT NULL, gender integer NOT NULL, country integer NOT NULL, region integer NOT NULL,
    submitted_at timestamptz NOT NULL DEFAULT now()
);

-- Global Terminal gallery categories are the box label or species, respectively.
CREATE TABLE dwc.pkmn_terminal_gallery (
    serial bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind text NOT NULL,
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    category bigint NOT NULL CHECK (category BETWEEN 0 AND 4294967295),
    data bytea NOT NULL,
    CHECK ((kind='box' AND octet_length(data)=540)
        OR (kind='dressup' AND octet_length(data)=224)
        OR (kind='musical' AND octet_length(data)=560))
);
CREATE INDEX pkmn_terminal_gallery_search ON dwc.pkmn_terminal_gallery (kind,category,serial DESC);

CREATE SEQUENCE dwc.pkmn_video_id MAXVALUE 899999999999;
CREATE TABLE dwc.pkmn_terminal_videos (
    id bigint PRIMARY KEY,
    serial bigint NOT NULL UNIQUE,
    gen smallint NOT NULL CHECK (gen IN (4,5)),
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    header bytea NOT NULL, data bytea NOT NULL, signature bytea NOT NULL,
    metagame smallint NOT NULL, country smallint NOT NULL, region smallint NOT NULL,
    party integer[] NOT NULL,
    views bigint NOT NULL DEFAULT 0, saves bigint NOT NULL DEFAULT 0,
    popularity double precision NOT NULL DEFAULT 5,
    observed_at timestamptz NOT NULL DEFAULT now(),
    CHECK (octet_length(signature)<=256),
    CHECK ((gen=4 AND octet_length(header)=228 AND octet_length(data)=7272)
        OR (gen=5 AND octet_length(header)=196 AND octet_length(data)=6112))
);
ALTER SEQUENCE dwc.pkmn_video_id OWNED BY dwc.pkmn_terminal_videos.id;
CREATE INDEX pkmn_terminal_videos_search ON dwc.pkmn_terminal_videos (gen,id DESC);

CREATE TABLE dwc.pkmn_trainer_periods (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
    record_types smallint[] NOT NULL CHECK (
        array_ndims(record_types)=1 AND cardinality(record_types)=3
        AND array_position(record_types,NULL) IS NULL
        AND 0 <= ALL(record_types) AND 255 >= ALL(record_types)
    ),
    EXCLUDE USING gist (tstzrange(starts_at,ends_at,'[)') WITH &&)
);
CREATE TABLE dwc.pkmn_trainer_scores (
    period bigint NOT NULL REFERENCES dwc.pkmn_trainer_periods,
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    trainer_class smallint NOT NULL, birth_month smallint NOT NULL, species integer NOT NULL,
    record_type smallint NOT NULL,
    score bigint NOT NULL CHECK (score BETWEEN 0 AND 4294967295),
    PRIMARY KEY (period,pid,record_type)
);
