CREATE SCHEMA ea;

CREATE TABLE ea.cnc_content (
    path text NOT NULL,
    body bytea NOT NULL,
    last_modified text NOT NULL,
    CONSTRAINT cnc_content_body_check CHECK ((octet_length(body) <= 1048576)),
    CONSTRAINT cnc_content_last_modified_check CHECK ((((octet_length(last_modified) >= 1) AND (octet_length(last_modified) <= 128)) AND (last_modified !~ '[[:cntrl:]]'::text))),
    CONSTRAINT cnc_content_path_check CHECK (((octet_length(path) >= 1) AND (octet_length(path) <= 2048)))
);

CREATE TABLE ea.cnc_ladder_reports (
    report_id bigint NOT NULL,
    gamename text NOT NULL,
    received_at timestamp with time zone DEFAULT now() NOT NULL,
    source_ip inet NOT NULL,
    body bytea NOT NULL,
    CONSTRAINT cnc_ladder_reports_body_check CHECK (((octet_length(body) >= 1) AND (octet_length(body) <= 16384))),
    CONSTRAINT cnc_ladder_reports_gamename_check CHECK ((gamename = ANY (ARRAY['ccgenerals'::text, 'ccgenzh'::text])))
);

CREATE SEQUENCE ea.cnc_ladder_reports_report_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE ea.cnc_ladder_reports_report_id_seq OWNED BY ea.cnc_ladder_reports.report_id;

CREATE TABLE ea.crysis2_telemetry_files (
    file_id text NOT NULL,
    payload bytea NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT crysis2_telemetry_files_file_id_check CHECK (octet_length(file_id) BETWEEN 1 AND 64),
    CONSTRAINT crysis2_telemetry_files_payload_check CHECK ((octet_length(payload) <= 67108864))
);

CREATE TABLE ea.crysis2_telemetry_uploads (
    upload_id uuid NOT NULL,
    file_id text NOT NULL,
    received_at timestamp with time zone DEFAULT now() NOT NULL,
    metadata jsonb NOT NULL,
    payload bytea NOT NULL,
    CONSTRAINT crysis2_telemetry_uploads_payload_check CHECK ((octet_length(payload) <= 67108864))
);

CREATE TABLE ea.crysis2_webdata (
    name text NOT NULL,
    body bytea NOT NULL,
    CONSTRAINT crysis2_webdata_body_check CHECK ((octet_length(body) <= 1048576)),
    CONSTRAINT crysis2_webdata_name_check CHECK (((octet_length(name) >= 1) AND (octet_length(name) <= 128)))
);

CREATE TABLE ea.fesl_accounts (
    user_id bigint NOT NULL,
    account_profile_id bigint NOT NULL,
    login text NOT NULL,
    email text NOT NULL,
    account_grant text NOT NULL,
    grant_envelope text DEFAULT '' NOT NULL,
    display_name text NOT NULL,
    country text DEFAULT 'US'::text NOT NULL,
    country_description text DEFAULT ''::text NOT NULL,
    parental_email text DEFAULT ''::text NOT NULL,
    third_party_mail_flag smallint DEFAULT 0 NOT NULL,
    dob_day smallint,
    dob_month smallint,
    dob_year integer,
    zip_code text DEFAULT ''::text NOT NULL,
    gender text DEFAULT ''::text NOT NULL,
    ea_mail_flag smallint DEFAULT 0 NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT fesl_accounts_account_profile_id_check CHECK (((account_profile_id >= 0) AND (account_profile_id <= '4294967295'::bigint))),
    CONSTRAINT fesl_accounts_email_check CHECK ((email <> ''::text)),
    CONSTRAINT fesl_accounts_login_check CHECK ((login <> ''::text)),
    CONSTRAINT fesl_accounts_user_id_check CHECK (((user_id >= 0) AND (user_id <= '4294967295'::bigint)))
);

CREATE TABLE ea.fesl_entitlements (
    user_id bigint NOT NULL,
    entitlement_id text NOT NULL,
    entitlement_tag text NOT NULL,
    status text NOT NULL,
    group_name text NOT NULL,
    product_catalog text NOT NULL,
    product_id text NOT NULL,
    expires boolean DEFAULT false NOT NULL,
    grant_start_date text DEFAULT ''::text NOT NULL,
    grant_end_date text DEFAULT ''::text NOT NULL,
    attributes jsonb DEFAULT '[]'::jsonb NOT NULL,
    CONSTRAINT fesl_entitlements_attributes_check CHECK ((jsonb_typeof(attributes) = 'array'::text))
);

CREATE TABLE ea.fesl_game_features (
    user_id bigint NOT NULL,
    game_feature_id text NOT NULL,
    status integer NOT NULL,
    entitlement_expiration_days integer NOT NULL,
    entitlement_expiration_date text DEFAULT ''::text NOT NULL,
    message text DEFAULT ''::text NOT NULL
);

CREATE TABLE ea.fesl_grants (
    token_hash character varying(64) NOT NULL,
    user_id bigint NOT NULL,
    profile_id bigint NOT NULL,
    expires_at bigint NOT NULL
);

CREATE TABLE ea.fesl_personas (
    profile_id bigint NOT NULL,
    user_id bigint NOT NULL,
    name text NOT NULL,
    CONSTRAINT fesl_personas_name_check CHECK ((name <> ''::text)),
    CONSTRAINT fesl_personas_profile_id_check CHECK (((profile_id >= 0) AND (profile_id <= '4294967295'::bigint)))
);

CREATE TABLE ea.fesl_sessions (
    connection_id text NOT NULL,
    sequence bigint DEFAULT 0 NOT NULL,
    user_id bigint,
    profile_id bigint,
    lkey text,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT fesl_sessions_check CHECK (((user_id IS NULL) = (lkey IS NULL))),
    CONSTRAINT fesl_sessions_sequence_check CHECK (((sequence >= 0) AND (sequence <= '4294967295'::bigint)))
);

CREATE TABLE ea.fesl_title_data (
    domain text NOT NULL,
    min_ping_sites_to_ping integer DEFAULT 0 NOT NULL,
    ping_sites jsonb DEFAULT '[]'::jsonb NOT NULL,
    telemetry_token text DEFAULT ''::text NOT NULL,
    telemetry_enabled text DEFAULT ''::text NOT NULL,
    telemetry_disabled text DEFAULT ''::text NOT NULL,
    telemetry_filters text DEFAULT ''::text NOT NULL,
    CONSTRAINT fesl_title_data_check CHECK (((jsonb_typeof(ping_sites) = 'array'::text) AND ((min_ping_sites_to_ping >= 0) AND (min_ping_sites_to_ping <= jsonb_array_length(ping_sites))))),
    CONSTRAINT fesl_title_data_domain_check CHECK (((octet_length(domain) >= 1) AND (octet_length(domain) <= 128)))
);

CREATE TABLE ea.theater_games (
    id bigint NOT NULL,
    owner text NOT NULL,
    fields jsonb NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT theater_games_fields_check CHECK ((jsonb_typeof(fields) = 'object'::text))
);

ALTER TABLE ea.theater_games ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME ea.theater_games_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE ea.theater_players (
    game_id bigint NOT NULL,
    pid text NOT NULL,
    owner text NOT NULL,
    fields jsonb NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT theater_players_fields_check CHECK ((jsonb_typeof(fields) = 'object'::text)),
    CONSTRAINT theater_players_pid_check CHECK (((octet_length(pid) >= 1) AND (octet_length(pid) <= 256)))
);

ALTER TABLE ONLY ea.cnc_ladder_reports ALTER COLUMN report_id SET DEFAULT nextval('ea.cnc_ladder_reports_report_id_seq'::regclass);

ALTER TABLE ONLY ea.cnc_content
    ADD CONSTRAINT cnc_content_pkey PRIMARY KEY (path);

ALTER TABLE ONLY ea.cnc_ladder_reports
    ADD CONSTRAINT cnc_ladder_reports_pkey PRIMARY KEY (report_id);

ALTER TABLE ONLY ea.crysis2_telemetry_files
    ADD CONSTRAINT crysis2_telemetry_files_pkey PRIMARY KEY (file_id);

ALTER TABLE ONLY ea.crysis2_telemetry_uploads
    ADD CONSTRAINT crysis2_telemetry_uploads_pkey PRIMARY KEY (upload_id);

ALTER TABLE ONLY ea.crysis2_webdata
    ADD CONSTRAINT crysis2_webdata_pkey PRIMARY KEY (name);

ALTER TABLE ONLY ea.fesl_accounts
    ADD CONSTRAINT fesl_accounts_pkey PRIMARY KEY (user_id);

ALTER TABLE ONLY ea.fesl_entitlements
    ADD CONSTRAINT fesl_entitlements_pkey PRIMARY KEY (user_id, entitlement_id);

ALTER TABLE ONLY ea.fesl_game_features
    ADD CONSTRAINT fesl_game_features_pkey PRIMARY KEY (user_id, game_feature_id);

ALTER TABLE ONLY ea.fesl_grants
    ADD CONSTRAINT fesl_grants_pkey PRIMARY KEY (token_hash);

ALTER TABLE ONLY ea.fesl_personas
    ADD CONSTRAINT fesl_personas_pkey PRIMARY KEY (profile_id);

ALTER TABLE ONLY ea.fesl_personas
    ADD CONSTRAINT fesl_personas_user_id_profile_id_key UNIQUE (user_id, profile_id);

ALTER TABLE ONLY ea.fesl_sessions
    ADD CONSTRAINT fesl_sessions_pkey PRIMARY KEY (connection_id);

ALTER TABLE ONLY ea.fesl_title_data
    ADD CONSTRAINT fesl_title_data_pkey PRIMARY KEY (domain);

ALTER TABLE ONLY ea.theater_games
    ADD CONSTRAINT theater_games_pkey PRIMARY KEY (id);

ALTER TABLE ONLY ea.theater_players
    ADD CONSTRAINT theater_players_pkey PRIMARY KEY (game_id, pid);

CREATE INDEX cnc_ladder_reports_received_idx ON ea.cnc_ladder_reports USING btree (received_at);

CREATE INDEX crysis2_telemetry_uploads_file_idx ON ea.crysis2_telemetry_uploads USING btree (file_id, received_at);

CREATE UNIQUE INDEX fesl_email ON ea.fesl_accounts USING btree (lower(email));

CREATE INDEX fesl_grant_expiry ON ea.fesl_grants USING btree (expires_at);

CREATE INDEX fesl_grant_profile ON ea.fesl_grants USING btree (user_id, profile_id);

CREATE UNIQUE INDEX fesl_login ON ea.fesl_accounts USING btree (lower(login));

CREATE UNIQUE INDEX fesl_persona_name ON ea.fesl_personas USING btree (lower(name));

CREATE INDEX fesl_session_expiry ON ea.fesl_sessions USING btree (expires_at);

CREATE INDEX theater_game_expiry ON ea.theater_games USING btree (expires_at);

CREATE INDEX theater_game_owner ON ea.theater_games USING btree (owner);

CREATE INDEX theater_player_expiry ON ea.theater_players USING btree (expires_at);

CREATE INDEX theater_player_owner ON ea.theater_players USING btree (owner);

ALTER TABLE ONLY ea.crysis2_telemetry_uploads
    ADD CONSTRAINT crysis2_telemetry_uploads_file_id_fkey FOREIGN KEY (file_id) REFERENCES ea.crysis2_telemetry_files(file_id);

ALTER TABLE ONLY ea.fesl_entitlements
    ADD CONSTRAINT fesl_entitlements_user_id_fkey FOREIGN KEY (user_id) REFERENCES ea.fesl_accounts(user_id) ON DELETE CASCADE;

ALTER TABLE ONLY ea.fesl_game_features
    ADD CONSTRAINT fesl_game_features_user_id_fkey FOREIGN KEY (user_id) REFERENCES ea.fesl_accounts(user_id) ON DELETE CASCADE;

ALTER TABLE ONLY ea.fesl_grants
    ADD CONSTRAINT fesl_grants_user_id_fkey FOREIGN KEY (user_id) REFERENCES ea.fesl_accounts(user_id) ON DELETE CASCADE;

ALTER TABLE ONLY ea.fesl_personas
    ADD CONSTRAINT fesl_personas_user_id_fkey FOREIGN KEY (user_id) REFERENCES ea.fesl_accounts(user_id) ON DELETE CASCADE;

ALTER TABLE ONLY ea.fesl_sessions
    ADD CONSTRAINT fesl_sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES ea.fesl_accounts(user_id) ON DELETE CASCADE;

ALTER TABLE ONLY ea.fesl_sessions
    ADD CONSTRAINT fesl_sessions_user_id_profile_id_fkey FOREIGN KEY (user_id, profile_id) REFERENCES ea.fesl_personas(user_id, profile_id) ON DELETE CASCADE;

ALTER TABLE ONLY ea.theater_players
    ADD CONSTRAINT theater_players_game_id_fkey FOREIGN KEY (game_id) REFERENCES ea.theater_games(id) ON DELETE CASCADE;
