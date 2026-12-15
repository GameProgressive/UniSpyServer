-- Ordered arrays of key/value pairs retain duplicate INI entries and their order.
CREATE TABLE gamespy.arcade_services (
    key text PRIMARY KEY CHECK (key ~ '^[a-zA-Z0-9_+.-]{1,128}$'),
    enabled boolean NOT NULL DEFAULT true,
    product_ids bigint[],
    distribution_ids bigint[] NOT NULL DEFAULT '{}',
    feature_ids text[] NOT NULL DEFAULT '{}',
    detection_modified bigint NOT NULL DEFAULT 0 CHECK (detection_modified >= 0),
    definition_modified bigint NOT NULL DEFAULT 0 CHECK (definition_modified >= 0),
    files_modified bigint NOT NULL DEFAULT 0 CHECK (files_modified >= 0),
    detection jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(detection) = 'array'),
    definition jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(definition) = 'array'),
    file_set_version bigint NOT NULL DEFAULT 0 CHECK (file_set_version BETWEEN 0 AND 4294967295)
);
CREATE UNIQUE INDEX arcade_service_key ON gamespy.arcade_services(lower(key));

CREATE TABLE gamespy.arcade_service_files (
    service_key text NOT NULL REFERENCES gamespy.arcade_services(key) ON DELETE CASCADE,
    name text NOT NULL CHECK (octet_length(name) BETWEEN 1 AND 512 AND name !~ '[[:cntrl:]=]'),
    display_order integer NOT NULL DEFAULT 0,
    mandatory smallint NOT NULL DEFAULT 0 CHECK (mandatory BETWEEN 0 AND 255),
    download_time smallint NOT NULL DEFAULT 0 CHECK (download_time BETWEEN 0 AND 255),
    content_type text NOT NULL DEFAULT 'application/octet-stream' CHECK (content_type !~ '[[:cntrl:]]'),
    body bytea NOT NULL CHECK (octet_length(body) <= 16777216),
    md5 text GENERATED ALWAYS AS (md5(body)) STORED,
    PRIMARY KEY(service_key,name)
);
CREATE UNIQUE INDEX arcade_file_name ON gamespy.arcade_service_files(service_key,lower(name));

CREATE TABLE gamespy.arcade_documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    host text NOT NULL CHECK (host = lower(host) AND octet_length(host) BETWEEN 1 AND 255),
    path text NOT NULL CHECK (left(path,1) = '/' AND octet_length(path) <= 1024),
    query text NOT NULL DEFAULT '',
    captured_at timestamptz NOT NULL DEFAULT now(),
    content_type text NOT NULL CHECK (content_type !~ '[[:cntrl:]]'),
    cache_control text NOT NULL DEFAULT 'no-cache' CHECK (cache_control !~ '[[:cntrl:]]'),
    body bytea NOT NULL CHECK (octet_length(body) <= 16777216),
    sha256 bytea GENERATED ALWAYS AS (sha256(body)) STORED
);
CREATE INDEX arcade_document_lookup ON gamespy.arcade_documents
    (host,lower(rtrim(path,'/')),md5(query),captured_at DESC);

CREATE TABLE gamespy.arcade_file_publications (
    file_id integer NOT NULL,
    gamename text NOT NULL DEFAULT '',
    title text NOT NULL,
    category text NOT NULL DEFAULT '',
    summary text NOT NULL DEFAULT '',
    enabled boolean NOT NULL DEFAULT true,
    published_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(file_id,gamename),
    FOREIGN KEY(file_id,gamename) REFERENCES gamespy.pt_files ON DELETE CASCADE
);

CREATE TABLE gamespy.arcade_crash_reports (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    received_at timestamptz NOT NULL DEFAULT now(),
    metadata jsonb NOT NULL,
    content_type text NOT NULL,
    body bytea NOT NULL CHECK (octet_length(body) <= 8388608)
);

CREATE TABLE gamespy.arcade_user_files (
    profile_id integer NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    public_path text PRIMARY KEY,
    body bytea NOT NULL CHECK (octet_length(body) <= 65536),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE gamespy.arcade_profile_images (
    profile_id integer NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    public_path text PRIMARY KEY,
    body bytea NOT NULL CHECK (octet_length(body) <= 2097152),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE gamespy.arcade_chatclubs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    profile_id integer NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    title text NOT NULL,
    private_password bytea,
    channel text GENERATED ALWAYS AS ('#gsp!cc_' || profile_id::text || '_' ||
        upper(lpad(to_hex(id & 16777215),6,'0'))) STORED UNIQUE
);
CREATE UNIQUE INDEX arcade_room_titles ON gamespy.arcade_chatclubs(lower(split_part(title,'|',1)));
CREATE INDEX arcade_room_owners ON gamespy.arcade_chatclubs(profile_id);

CREATE TABLE gamespy.arcade_arena_ladders (
    ladder_id bigint PRIMARY KEY CHECK (ladder_id BETWEEN 1 AND 4294967295),
    title text NOT NULL,
    enabled boolean NOT NULL DEFAULT true
);
CREATE TABLE gamespy.arcade_arena_endpoints (
    host text NOT NULL CHECK(host = lower(host)),
    ladder_id bigint NOT NULL REFERENCES gamespy.arcade_arena_ladders ON DELETE CASCADE,
    atlas_game_id integer,
    atlas_version bigint,
    atlas_category varchar(16) CHECK (atlas_category IN ('Overall','Ranked_1v1','Ranked_2v2')),
    CHECK (num_nonnulls(atlas_game_id, atlas_version, atlas_category) IN (0, 3)),
    PRIMARY KEY(host,ladder_id)
);
CREATE TABLE gamespy.arcade_arena_teams (
    team_id bigint PRIMARY KEY,
    ladder_id bigint NOT NULL REFERENCES gamespy.arcade_arena_ladders ON DELETE CASCADE,
    owner_profileid integer NOT NULL,
    title text NOT NULL,
    rating bigint NOT NULL DEFAULT 0,
    wins integer NOT NULL DEFAULT 0
);
CREATE INDEX arcade_arena_order ON gamespy.arcade_arena_teams(ladder_id,rating DESC,wins DESC);
CREATE TABLE gamespy.arcade_arena_members (
    team_id bigint NOT NULL REFERENCES gamespy.arcade_arena_teams ON DELETE CASCADE,
    profileid integer NOT NULL,
    PRIMARY KEY(team_id, profileid)
);
