CREATE SCHEMA dwc;

CREATE TABLE dwc.dls1_content (
    environment text NOT NULL,
    gamecd text NOT NULL,
    filename text NOT NULL,
    description text NOT NULL,
    attr1 text NOT NULL,
    attr2 text NOT NULL,
    attr3 text NOT NULL,
    starts_at bigint,
    ends_at bigint,
    asset_size integer NOT NULL CHECK (asset_size BETWEEN 0 AND 3145728),
    body bytea NOT NULL,
    CONSTRAINT dls1_content_attr1_check CHECK (((char_length(attr1) <= 10) AND (attr1 !~ '[[:cntrl:]]'::text))),
    CONSTRAINT dls1_content_attr2_check CHECK (((char_length(attr2) <= 10) AND (attr2 !~ '[[:cntrl:]]'::text))),
    CONSTRAINT dls1_content_attr3_check CHECK (((char_length(attr3) <= 10) AND (attr3 !~ '[[:cntrl:]]'::text))),
    CONSTRAINT dls1_content_body_check CHECK ((octet_length(body) <= 3145728)),
    CONSTRAINT dls1_content_check CHECK ((starts_at <= ends_at)),
    CONSTRAINT dls1_content_description_check CHECK (((char_length(description) <= 136) AND (description !~ '[[:cntrl:]]'::text))),
    CONSTRAINT dls1_content_environment_check CHECK ((environment = ANY (ARRAY['development'::text, 'production'::text]))),
    CONSTRAINT dls1_content_filename_check CHECK ((((char_length(filename) >= 1) AND (char_length(filename) <= 32)) AND (filename <> ALL (ARRAY['.'::text, '..'::text])) AND (filename !~ '[/\\[:cntrl:]]'::text))),
    CONSTRAINT dls1_content_gamecd_check CHECK ((gamecd ~ '^[0-9A-Z]{4}$'::text))
);

CREATE TABLE dwc.dls1_policies (
    environment text DEFAULT 'development'::text NOT NULL,
    gamecd text NOT NULL,
    selection_mode text NOT NULL,
    force_single_count boolean DEFAULT false NOT NULL,
    account_grant text,
    grant_envelope text,
    enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT dls1_policies_environment_check CHECK ((environment = ANY (ARRAY['development'::text, 'production'::text]))),
    CONSTRAINT dls1_policies_gamecd_check CHECK ((gamecd ~ '^[0-9A-Z]{4}$'::text)),
    CONSTRAINT dls1_grant_pair CHECK ((account_grant IS NULL) = (grant_envelope IS NULL)),
    CONSTRAINT dls1_policies_selection_mode_check CHECK ((selection_mode = ANY (ARRAY['standard'::text, 'token_date_single'::text])))
);

CREATE TABLE dwc.gamestats2_bans (
    title text NOT NULL,
    pid bigint NOT NULL,
    region_mask bigint NOT NULL,
    reason text,
    updated_at bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL,
    CONSTRAINT gamestats2_bans_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint))),
    CONSTRAINT gamestats2_bans_region_mask_check CHECK (((region_mask >= 1) AND (region_mask <= '4294967295'::bigint)))
);

CREATE TABLE dwc.gamestats2_challenges (
    title text NOT NULL,
    endpoint text NOT NULL,
    pid bigint NOT NULL,
    lease_id text NOT NULL,
    expires_at bigint NOT NULL,
    CONSTRAINT gamestats2_challenges_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

CREATE TABLE dwc.gamestats2_rankings (
    title text NOT NULL,
    pid bigint NOT NULL,
    category integer NOT NULL,
    region bigint NOT NULL,
    score integer NOT NULL,
    data bytea NOT NULL,
    updated_at bigint NOT NULL,
    CONSTRAINT gamestats2_rankings_category_check CHECK (((category >= 0) AND (category <= 1000))),
    CONSTRAINT gamestats2_rankings_data_check CHECK ((octet_length(data) <= 764)),
    CONSTRAINT gamestats2_rankings_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint))),
    CONSTRAINT gamestats2_rankings_region_check CHECK (((region >= 1) AND (region <= '4294967295'::bigint)))
);

CREATE TABLE dwc.gamestats2_titles (
    gamename text NOT NULL,
    ranking_key character varying(52) NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    updated_at bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL,
    CONSTRAINT gamestats2_titles_gamename_check CHECK ((gamename ~ '^[A-Za-z0-9_-]+$'::text)),
    CONSTRAINT gamestats2_titles_ranking_key_check CHECK (((octet_length((ranking_key)::text) = 52) AND ("right"((ranking_key)::text, 32) ~ '^[0-9A-Fa-f]{32}$'::text) AND (SUBSTRING(ranking_key FROM 37 FOR 8) <> '00000000'::text)))
);

CREATE TABLE dwc.gts_battle (
    generation smallint NOT NULL,
    pid bigint NOT NULL,
    rank smallint NOT NULL,
    room smallint NOT NULL,
    wins smallint NOT NULL,
    "position" smallint NOT NULL,
    body bytea NOT NULL,
    leader bytea,
    led_at timestamp with time zone,
    CONSTRAINT gts_battle_check CHECK ((octet_length(body) =
CASE generation
    WHEN 4 THEN 228
    ELSE 240
END)),
    CONSTRAINT gts_battle_check1 CHECK (((leader IS NULL) = (led_at IS NULL))),
    CONSTRAINT gts_battle_generation_check CHECK ((generation = ANY (ARRAY[4, 5]))),
    CONSTRAINT gts_battle_leader_check CHECK ((octet_length(leader) = 34)),
    CONSTRAINT gts_battle_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint))),
    CONSTRAINT gts_battle_position_check CHECK ((("position" >= 0) AND ("position" <= 4095))),
    CONSTRAINT gts_battle_rank_check CHECK (((rank >= 0) AND (rank <= 9))),
    CONSTRAINT gts_battle_room_check CHECK (((room >= 0) AND (room <= 49))),
    CONSTRAINT gts_battle_wins_check CHECK (((wins >= 1) AND (wins <= 7)))
);

CREATE TABLE dwc.gts_history (
    id bigint NOT NULL,
    trade_id bigint NOT NULL,
    generation smallint NOT NULL,
    pid bigint NOT NULL,
    partner_pid bigint,
    action text NOT NULL,
    body bytea NOT NULL,
    created_at bigint NOT NULL,
    CONSTRAINT gts_history_action_check CHECK ((action = ANY (ARRAY['offered'::text, 'received'::text, 'withdrawn'::text]))),
    CONSTRAINT gts_history_check CHECK ((octet_length(body) =
CASE generation
    WHEN 4 THEN 292
    ELSE 296
END)),
    CONSTRAINT gts_history_generation_check CHECK ((generation = ANY (ARRAY[4, 5])))
);

ALTER TABLE dwc.gts_history ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME dwc.gts_history_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE dwc.gts_pending (
    criteria integer[] NOT NULL,
    country integer NOT NULL,
    generation smallint NOT NULL,
    pid bigint NOT NULL,
    exchange boolean NOT NULL,
    trade_id bigint,
    body bytea NOT NULL,
    created_at bigint NOT NULL,
    CONSTRAINT gts_pending_check CHECK ((octet_length(body) =
CASE generation
    WHEN 4 THEN 292
    ELSE 296
END)),
    CONSTRAINT gts_pending_check1 CHECK ((exchange = (trade_id IS NOT NULL))),
    CONSTRAINT gts_pending_generation_check CHECK ((generation = ANY (ARRAY[4, 5]))),
    CONSTRAINT gts_pending_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

CREATE TABLE dwc.gts_profiles (
    generation smallint NOT NULL,
    pid bigint NOT NULL,
    body bytea,
    last_search bigint,
    updated_at bigint NOT NULL,
    CONSTRAINT gts_profiles_body_check CHECK ((octet_length(body) = 100)),
    CONSTRAINT gts_profiles_generation_check CHECK ((generation = ANY (ARRAY[4, 5]))),
    CONSTRAINT gts_profiles_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

CREATE TABLE dwc.gts_records (
    criteria integer[] NOT NULL,
    country integer NOT NULL,
    original bytea,
    traded_at bigint,
    trade_id bigint NOT NULL,
    generation smallint NOT NULL,
    pid bigint NOT NULL,
    body bytea NOT NULL,
    deposited_at bigint NOT NULL,
    exchanged boolean DEFAULT false NOT NULL,
    locked_by bigint,
    locked_until bigint,
    CONSTRAINT gts_records_check CHECK ((octet_length(body) =
CASE generation
    WHEN 4 THEN 292
    ELSE 296
END)),
    CONSTRAINT gts_records_check1 CHECK (((locked_by IS NULL) = (locked_until IS NULL))),
    CONSTRAINT gts_records_generation_check CHECK ((generation = ANY (ARRAY[4, 5]))),
    CONSTRAINT gts_records_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

ALTER TABLE dwc.gts_records ALTER COLUMN trade_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME dwc.gts_records_trade_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE dwc.mkw_active (
    game_id bigint NOT NULL,
    competition_id integer NOT NULL,
    region text NOT NULL,
    language text NOT NULL,
    course_id integer NOT NULL,
    event_id integer NOT NULL,
    active_from bigint NOT NULL,
    active_until bigint,
    CONSTRAINT mkw_active_check CHECK ((active_until > active_from)),
    CONSTRAINT mkw_active_course_id_check CHECK (((course_id >= 32) AND (course_id <= 65535))),
    CONSTRAINT mkw_active_event_id_check CHECK (((event_id >= 1) AND (event_id <= 2147483584)))
);

CREATE TABLE dwc.mkw_competitions (
    game_id bigint NOT NULL,
    competition_id integer NOT NULL,
    rkc_payload bytea NOT NULL,
    rkc_source text NOT NULL,
    max_time_ms integer NOT NULL,
    CONSTRAINT mkw_competitions_competition_id_check CHECK (((competition_id >= 1) AND (competition_id <= 49))),
    CONSTRAINT mkw_competitions_rkc_payload_check CHECK (((octet_length(rkc_payload) >= 80) AND (octet_length(rkc_payload) <= 20480)))
);

CREATE TABLE dwc.mkw_contests (
    game_id bigint NOT NULL,
    region_id bigint NOT NULL,
    course_id bigint NOT NULL,
    contest_message text NOT NULL,
    special_message text NOT NULL,
    ghosts jsonb NOT NULL
);

CREATE TABLE dwc.mkw_downloads (
    game_id bigint NOT NULL,
    file_name text NOT NULL,
    payload bytea NOT NULL,
    content_type text NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT mkw_downloads_payload_check CHECK (((octet_length(payload) >= 1) AND (octet_length(payload) <= 8388608)))
);

CREATE TABLE dwc.mkw_localizations (
    game_id bigint NOT NULL,
    competition_id integer NOT NULL,
    region text NOT NULL,
    language text NOT NULL,
    details jsonb NOT NULL
);

CREATE TABLE dwc.mkw_rankings (
    game_id bigint NOT NULL,
    region_id bigint NOT NULL,
    course_id bigint NOT NULL,
    event_id bigint DEFAULT 0 NOT NULL,
    profile_id bigint NOT NULL,
    time_ms bigint NOT NULL,
    user_data bytea NOT NULL,
    ghost_file bigint,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT mkw_rankings_time_ms_check CHECK ((time_ms > 0)),
    CONSTRAINT mkw_rankings_user_data_check CHECK ((octet_length(user_data) = 80))
);

CREATE TABLE dwc.mkw_regions (
    game_id bigint NOT NULL,
    region_id bigint NOT NULL,
    region_name text NOT NULL
);

CREATE TABLE dwc.nas_accounts (
    userid bigint NOT NULL,
    grant_envelope text,
    account_grant text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT nas_accounts_check CHECK ((grant_envelope IS NULL) = (account_grant IS NULL)),
    CONSTRAINT nas_accounts_userid_check CHECK (((userid > 0) AND (userid < '8796093022208'::bigint)))
);

CREATE TABLE dwc.nas_logins (
    token_hash character varying(64) NOT NULL,
    userid bigint NOT NULL,
    profileid bigint NOT NULL,
    gamecd character varying(4) NOT NULL,
    gsbrcd character varying(11),
    ip_address inet,
    devtime text,
    login_day integer CHECK (login_day BETWEEN 1 AND 366),
    issued_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT nas_logins_gamecd_check CHECK (((gamecd)::text ~ '^[A-Za-z0-9]{4}$'::text)),
    CONSTRAINT nas_logins_profileid_check CHECK (((profileid >= 0) AND (profileid <= '4294967295'::bigint))),
    CONSTRAINT nas_logins_token_hash_check CHECK (((token_hash)::text ~ '^[a-f0-9]{64}$'::text))
);

CREATE TABLE dwc.nas_profiles (
    userid bigint NOT NULL,
    gsbrcd character varying(11) NOT NULL,
    macadr text,
    apinfo text,
    csnum text,
    cfc text,
    bssid text,
    birth text,
    region text,
    sdkver text,
    makercd text,
    unitcd text,
    lang text,
    devtime text,
    devname text,
    ingamesn text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT nas_profiles_gsbrcd_check CHECK (((gsbrcd)::text ~ '^[A-Za-z0-9]{11}$'::text))
);

CREATE TABLE dwc.pkmn_gamesync_players (
    gsid text NOT NULL,
    owner_id text NOT NULL,
    status smallint NOT NULL,
    rom_code integer,
    language_code integer,
    dream_world integer DEFAULT 1 NOT NULL,
    uploaded_save bytea,
    download_payload bytea,
    memory_link_payload bytea,
    sleepy_bitlist bytea,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pkmn_gamesync_players_gsid_check CHECK ((length(gsid) = 10)),
    CONSTRAINT pkmn_gamesync_players_sleepy_bitlist_check CHECK ((octet_length(sleepy_bitlist) = 128)),
    CONSTRAINT pkmn_gamesync_players_status_check CHECK (((status >= 0) AND (status <= 3)))
);

CREATE TABLE dwc.pkmn_gamesync_sessions (
    token_digest bytea NOT NULL,
    owner_id text NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT pkmn_gamesync_sessions_token_digest_check CHECK ((octet_length(token_digest) = 32))
);

CREATE TABLE dwc.pkmn_plaza_profiles (
    pid bigint NOT NULL,
    data bytea NOT NULL,
    CONSTRAINT pkmn_plaza_profiles_data_check CHECK ((octet_length(data) = 164)),
    CONSTRAINT pkmn_plaza_profiles_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

CREATE TABLE dwc.pkmn_plaza_runtime (
    singleton boolean DEFAULT true NOT NULL,
    schedule bytea NOT NULL,
    vip bytea NOT NULL,
    questionnaire bytea NOT NULL,
    CONSTRAINT pkmn_plaza_runtime_questionnaire_check CHECK ((octet_length(questionnaire) = 728)),
    CONSTRAINT pkmn_plaza_runtime_singleton_check CHECK (singleton)
);

CREATE TABLE dwc.pkmn_plaza_submissions (
    id bigint NOT NULL,
    pid integer NOT NULL,
    request_context bytea NOT NULL,
    serial integer NOT NULL,
    question integer NOT NULL,
    answer integer NOT NULL,
    ot bigint NOT NULL,
    gender integer NOT NULL,
    country integer NOT NULL,
    region integer NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT pkmn_plaza_submissions_request_context_check CHECK ((octet_length(request_context) = 16))
);

ALTER TABLE dwc.pkmn_plaza_submissions ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME dwc.pkmn_plaza_submissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE dwc.pkmn_terminal_gallery (
    serial bigint NOT NULL,
    kind text NOT NULL,
    pid bigint NOT NULL,
    category bigint NOT NULL,
    data bytea NOT NULL,
    CONSTRAINT pkmn_terminal_gallery_category_check CHECK (((category >= 0) AND (category <= '4294967295'::bigint))),
    CONSTRAINT pkmn_terminal_gallery_check CHECK ((((kind = 'box'::text) AND (octet_length(data) = 540)) OR ((kind = 'dressup'::text) AND (octet_length(data) = 224)) OR ((kind = 'musical'::text) AND (octet_length(data) = 560)))),
    CONSTRAINT pkmn_terminal_gallery_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

ALTER TABLE dwc.pkmn_terminal_gallery ALTER COLUMN serial ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME dwc.pkmn_terminal_gallery_serial_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE dwc.pkmn_terminal_videos (
    id bigint NOT NULL,
    serial bigint NOT NULL,
    gen smallint NOT NULL,
    pid bigint NOT NULL,
    header bytea NOT NULL,
    data bytea NOT NULL,
    signature bytea NOT NULL,
    metagame smallint NOT NULL,
    country smallint NOT NULL,
    region smallint NOT NULL,
    party integer[] NOT NULL,
    views bigint DEFAULT 0 NOT NULL,
    saves bigint DEFAULT 0 NOT NULL,
    popularity double precision DEFAULT 5 NOT NULL,
    observed_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT pkmn_terminal_videos_check CHECK ((((gen = 4) AND (octet_length(header) = 228) AND (octet_length(data) = 7272)) OR ((gen = 5) AND (octet_length(header) = 196) AND (octet_length(data) = 6112)))),
    CONSTRAINT pkmn_terminal_videos_gen_check CHECK ((gen = ANY (ARRAY[4, 5]))),
    CONSTRAINT pkmn_terminal_videos_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint))),
    CONSTRAINT pkmn_terminal_videos_signature_check CHECK ((octet_length(signature) <= 256))
);

CREATE TABLE dwc.pkmn_trainer_periods (
    id bigint NOT NULL,
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    record_types smallint[] NOT NULL,
    CONSTRAINT pkmn_trainer_periods_check CHECK ((ends_at > starts_at)),
    CONSTRAINT pkmn_trainer_periods_record_types_check CHECK (((array_ndims(record_types) = 1) AND (cardinality(record_types) = 3) AND (array_position(record_types, NULL::smallint) IS NULL) AND (0 <= ALL (record_types)) AND (255 >= ALL (record_types))))
);

ALTER TABLE dwc.pkmn_trainer_periods ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME dwc.pkmn_trainer_periods_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE dwc.pkmn_trainer_scores (
    period bigint NOT NULL,
    pid bigint NOT NULL,
    trainer_class smallint NOT NULL,
    birth_month smallint NOT NULL,
    species integer NOT NULL,
    record_type smallint NOT NULL,
    score bigint NOT NULL,
    CONSTRAINT pkmn_trainer_scores_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint))),
    CONSTRAINT pkmn_trainer_scores_score_check CHECK (((score >= 0) AND (score <= '4294967295'::bigint)))
);

CREATE SEQUENCE dwc.pkmn_video_id
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    MAXVALUE 899999999999
    CACHE 1;

ALTER SEQUENCE dwc.pkmn_video_id OWNED BY dwc.pkmn_terminal_videos.id;

CREATE TABLE dwc.pkmn_wrapper_tokens (
    path text NOT NULL,
    pid bigint NOT NULL,
    token character varying(32) NOT NULL,
    expires_at bigint NOT NULL,
    CONSTRAINT pkmn_wrapper_tokens_pid_check CHECK (((pid >= 0) AND (pid <= '4294967295'::bigint)))
);

CREATE TABLE dwc.wapp_assets (
    path text NOT NULL,
    content_type text NOT NULL,
    etag text NOT NULL,
    last_modified timestamp with time zone NOT NULL,
    body bytea NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT wapp_assets_body_check CHECK (((octet_length(body) >= 1) AND (octet_length(body) <= 16777216))),
    CONSTRAINT wapp_assets_content_type_check CHECK ((((char_length(content_type) >= 1) AND (char_length(content_type) <= 128)) AND (content_type !~ '[[:cntrl:]]'::text))),
    CONSTRAINT wapp_assets_etag_check CHECK ((etag ~ '^"[0-9a-f]{64}"$'::text)),
    CONSTRAINT wapp_assets_path_check CHECK ((((octet_length(path) >= 1) AND (octet_length(path) <= 240)) AND (path !~ '[\\[:cntrl:]]'::text) AND (path !~ '(^|/)\.{1,2}(/|$)'::text)))
);

CREATE TABLE dwc.wc24_accounts (
    mlid text NOT NULL,
    account_grant text NOT NULL,
    grant_envelope text NOT NULL,
    mlchkid_hash text NOT NULL,
    disabled boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT wc24_accounts_mlid_check CHECK ((mlid ~ '^w[0-9]{16}$'::text))
);

CREATE TABLE dwc.wc24_download_content (
    content_key text NOT NULL,
    content_type text NOT NULL,
    body bytea NOT NULL,
    etag text NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT wc24_download_content_body_check CHECK (((octet_length(body) >= 1) AND (octet_length(body) <= 512000)))
);

CREATE TABLE dwc.wc24_download_tasks (
    task_id text NOT NULL,
    content_key text NOT NULL,
    owner_mlid text,
    settings jsonb NOT NULL
);

CREATE TABLE dwc.wc24_mail (
    id bigint NOT NULL,
    sender_mlid text NOT NULL,
    recipient_mlid text NOT NULL,
    message_id text,
    metadata jsonb NOT NULL,
    body bytea NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    delivered_at timestamp with time zone,
    CONSTRAINT wc24_mail_body_check CHECK (((octet_length(body) >= 1) AND (octet_length(body) <= 203776)))
);

ALTER TABLE dwc.wc24_mail ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME dwc.wc24_mail_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY dwc.dls1_content
    ADD CONSTRAINT dls1_content_pkey PRIMARY KEY (environment, gamecd, filename);

ALTER TABLE ONLY dwc.dls1_policies
    ADD CONSTRAINT dls1_policies_pkey PRIMARY KEY (environment, gamecd);

ALTER TABLE ONLY dwc.gamestats2_bans
    ADD CONSTRAINT gamestats2_bans_pkey PRIMARY KEY (title, pid, region_mask);

ALTER TABLE ONLY dwc.gamestats2_challenges
    ADD CONSTRAINT gamestats2_challenges_pkey PRIMARY KEY (title, endpoint, pid);

ALTER TABLE ONLY dwc.gamestats2_rankings
    ADD CONSTRAINT gamestats2_rankings_pkey PRIMARY KEY (title, pid, category);

ALTER TABLE ONLY dwc.gamestats2_titles
    ADD CONSTRAINT gamestats2_titles_pkey PRIMARY KEY (gamename);

ALTER TABLE ONLY dwc.gts_battle
    ADD CONSTRAINT gts_battle_generation_rank_room_position_key UNIQUE (generation, rank, room, "position") DEFERRABLE INITIALLY DEFERRED;

ALTER TABLE ONLY dwc.gts_battle
    ADD CONSTRAINT gts_battle_pkey PRIMARY KEY (generation, rank, room, pid);

ALTER TABLE ONLY dwc.gts_history
    ADD CONSTRAINT gts_history_pkey PRIMARY KEY (id);

ALTER TABLE ONLY dwc.gts_pending
    ADD CONSTRAINT gts_pending_pkey PRIMARY KEY (generation, pid, exchange);

ALTER TABLE ONLY dwc.gts_profiles
    ADD CONSTRAINT gts_profiles_pkey PRIMARY KEY (generation, pid);

ALTER TABLE ONLY dwc.gts_records
    ADD CONSTRAINT gts_records_generation_pid_key UNIQUE (generation, pid);

ALTER TABLE ONLY dwc.gts_records
    ADD CONSTRAINT gts_records_pkey PRIMARY KEY (trade_id);

ALTER TABLE ONLY dwc.mkw_active
    ADD CONSTRAINT mkw_active_pkey PRIMARY KEY (game_id, region, language);

ALTER TABLE ONLY dwc.mkw_competitions
    ADD CONSTRAINT mkw_competitions_pkey PRIMARY KEY (game_id, competition_id);

ALTER TABLE ONLY dwc.mkw_contests
    ADD CONSTRAINT mkw_contests_pkey PRIMARY KEY (game_id, region_id, course_id);

ALTER TABLE ONLY dwc.mkw_downloads
    ADD CONSTRAINT mkw_downloads_pkey PRIMARY KEY (game_id, file_name);

ALTER TABLE ONLY dwc.mkw_localizations
    ADD CONSTRAINT mkw_localizations_pkey PRIMARY KEY (game_id, competition_id, region, language);

ALTER TABLE ONLY dwc.mkw_rankings
    ADD CONSTRAINT mkw_rankings_pkey PRIMARY KEY (game_id, region_id, course_id, event_id, profile_id);

ALTER TABLE ONLY dwc.mkw_regions
    ADD CONSTRAINT mkw_regions_pkey PRIMARY KEY (game_id, region_id);

ALTER TABLE ONLY dwc.nas_accounts
    ADD CONSTRAINT nas_accounts_pkey PRIMARY KEY (userid);

ALTER TABLE ONLY dwc.nas_logins
    ADD CONSTRAINT nas_logins_pkey PRIMARY KEY (token_hash);

ALTER TABLE ONLY dwc.nas_profiles
    ADD CONSTRAINT nas_profiles_pkey PRIMARY KEY (userid, gsbrcd);

ALTER TABLE ONLY dwc.pkmn_gamesync_players
    ADD CONSTRAINT pkmn_gamesync_players_pkey PRIMARY KEY (gsid);

ALTER TABLE ONLY dwc.pkmn_gamesync_sessions
    ADD CONSTRAINT pkmn_gamesync_sessions_pkey PRIMARY KEY (token_digest);

ALTER TABLE ONLY dwc.pkmn_plaza_profiles
    ADD CONSTRAINT pkmn_plaza_profiles_pkey PRIMARY KEY (pid);

ALTER TABLE ONLY dwc.pkmn_plaza_runtime
    ADD CONSTRAINT pkmn_plaza_runtime_pkey PRIMARY KEY (singleton);

ALTER TABLE ONLY dwc.pkmn_plaza_submissions
    ADD CONSTRAINT pkmn_plaza_submissions_pkey PRIMARY KEY (id);

ALTER TABLE ONLY dwc.pkmn_terminal_gallery
    ADD CONSTRAINT pkmn_terminal_gallery_pkey PRIMARY KEY (serial);

ALTER TABLE ONLY dwc.pkmn_terminal_videos
    ADD CONSTRAINT pkmn_terminal_videos_pkey PRIMARY KEY (id);

ALTER TABLE ONLY dwc.pkmn_terminal_videos
    ADD CONSTRAINT pkmn_terminal_videos_serial_key UNIQUE (serial);

ALTER TABLE ONLY dwc.pkmn_trainer_periods
    ADD CONSTRAINT pkmn_trainer_periods_pkey PRIMARY KEY (id);

ALTER TABLE ONLY dwc.pkmn_trainer_periods
    ADD CONSTRAINT pkmn_trainer_periods_tstzrange_excl EXCLUDE USING gist (tstzrange(starts_at, ends_at, '[)'::text) WITH &&);

ALTER TABLE ONLY dwc.pkmn_trainer_scores
    ADD CONSTRAINT pkmn_trainer_scores_pkey PRIMARY KEY (period, pid, record_type);

ALTER TABLE ONLY dwc.pkmn_wrapper_tokens
    ADD CONSTRAINT pkmn_wrapper_tokens_pkey PRIMARY KEY (path, pid);

ALTER TABLE ONLY dwc.wapp_assets
    ADD CONSTRAINT wapp_assets_pkey PRIMARY KEY (path);

ALTER TABLE ONLY dwc.wc24_accounts
    ADD CONSTRAINT wc24_accounts_mlchkid_hash_key UNIQUE (mlchkid_hash);

ALTER TABLE ONLY dwc.wc24_accounts
    ADD CONSTRAINT wc24_accounts_pkey PRIMARY KEY (mlid);

ALTER TABLE ONLY dwc.wc24_download_content
    ADD CONSTRAINT wc24_download_content_pkey PRIMARY KEY (content_key);

ALTER TABLE ONLY dwc.wc24_download_tasks
    ADD CONSTRAINT wc24_download_tasks_pkey PRIMARY KEY (task_id);

ALTER TABLE ONLY dwc.wc24_mail
    ADD CONSTRAINT wc24_mail_pkey PRIMARY KEY (id);

ALTER TABLE ONLY dwc.wc24_mail
    ADD CONSTRAINT wc24_mail_recipient_mlid_message_id_key UNIQUE (recipient_mlid, message_id);

CREATE INDEX gamestats2_challenges_expiry ON dwc.gamestats2_challenges USING btree (expires_at);

CREATE INDEX gamestats2_rankings_score_asc ON dwc.gamestats2_rankings USING btree (title, category, score, pid);

CREATE INDEX gamestats2_rankings_score_desc ON dwc.gamestats2_rankings USING btree (title, category, score DESC, pid);

CREATE INDEX gamestats2_rankings_updated ON dwc.gamestats2_rankings USING btree (title, category, updated_at DESC);

CREATE UNIQUE INDEX gamestats2_titles_name ON dwc.gamestats2_titles USING btree (lower(gamename));

CREATE INDEX gts_pending_expiry ON dwc.gts_pending USING btree (created_at);

CREATE INDEX gts_search ON dwc.gts_records USING btree (generation, (criteria[1]), deposited_at DESC, trade_id DESC) WHERE (NOT exchanged);

CREATE INDEX mkw_standings ON dwc.mkw_rankings USING btree (game_id, region_id, course_id, event_id, time_ms, updated_at, profile_id);

CREATE INDEX nas_logins_expiry ON dwc.nas_logins USING btree (issued_at);

CREATE INDEX nas_logins_identity ON dwc.nas_logins USING btree (userid, gsbrcd, gamecd);

CREATE INDEX pkmn_gamesync_sessions_expiry ON dwc.pkmn_gamesync_sessions USING btree (expires_at);

CREATE INDEX pkmn_terminal_gallery_search ON dwc.pkmn_terminal_gallery USING btree (kind, category, serial DESC);

CREATE INDEX pkmn_terminal_videos_search ON dwc.pkmn_terminal_videos USING btree (gen, id DESC);

CREATE INDEX pkmn_wrapper_expiry ON dwc.pkmn_wrapper_tokens USING btree (expires_at);

CREATE INDEX wc24_download_key ON dwc.wc24_download_tasks USING btree (content_key);

CREATE INDEX wc24_download_owner ON dwc.wc24_download_tasks USING btree (owner_mlid);

CREATE INDEX wc24_mail_delivery ON dwc.wc24_mail USING btree (recipient_mlid, id) WHERE (delivered_at IS NOT NULL);

CREATE INDEX wc24_mail_recipient ON dwc.wc24_mail USING btree (recipient_mlid, id);

ALTER TABLE ONLY dwc.mkw_active
    ADD CONSTRAINT mkw_active_game_id_competition_id_region_language_fkey FOREIGN KEY (game_id, competition_id, region, language) REFERENCES dwc.mkw_localizations(game_id, competition_id, region, language);

ALTER TABLE ONLY dwc.mkw_localizations
    ADD CONSTRAINT mkw_localizations_game_id_competition_id_fkey FOREIGN KEY (game_id, competition_id) REFERENCES dwc.mkw_competitions(game_id, competition_id);

ALTER TABLE ONLY dwc.nas_logins
    ADD CONSTRAINT nas_logins_userid_fkey FOREIGN KEY (userid) REFERENCES dwc.nas_accounts(userid) ON DELETE CASCADE;

ALTER TABLE ONLY dwc.nas_logins
    ADD CONSTRAINT nas_logins_userid_gsbrcd_fkey FOREIGN KEY (userid, gsbrcd) REFERENCES dwc.nas_profiles(userid, gsbrcd) ON DELETE CASCADE;

ALTER TABLE ONLY dwc.nas_profiles
    ADD CONSTRAINT nas_profiles_userid_fkey FOREIGN KEY (userid) REFERENCES dwc.nas_accounts(userid) ON DELETE CASCADE;

ALTER TABLE ONLY dwc.pkmn_trainer_scores
    ADD CONSTRAINT pkmn_trainer_scores_period_fkey FOREIGN KEY (period) REFERENCES dwc.pkmn_trainer_periods(id);

ALTER TABLE ONLY dwc.wc24_download_tasks
    ADD CONSTRAINT wc24_download_tasks_content_key_fkey FOREIGN KEY (content_key) REFERENCES dwc.wc24_download_content(content_key) ON DELETE CASCADE;

ALTER TABLE ONLY dwc.wc24_download_tasks
    ADD CONSTRAINT wc24_download_tasks_owner_mlid_fkey FOREIGN KEY (owner_mlid) REFERENCES dwc.wc24_accounts(mlid) ON DELETE CASCADE;

ALTER TABLE ONLY dwc.wc24_mail
    ADD CONSTRAINT wc24_mail_recipient_mlid_fkey FOREIGN KEY (recipient_mlid) REFERENCES dwc.wc24_accounts(mlid) ON DELETE CASCADE;
