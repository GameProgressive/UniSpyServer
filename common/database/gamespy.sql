CREATE SCHEMA gamespy;

CREATE UNLOGGED TABLE gamespy.account_web_limits (
    client inet NOT NULL,
    window_start timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    requests integer DEFAULT 1 NOT NULL
);

CREATE TABLE gamespy.account_web_pages (
    path text NOT NULL,
    body bytea NOT NULL,
    CONSTRAINT account_web_pages_body_check CHECK ((octet_length(body) <= 1048576)),
    CONSTRAINT account_web_pages_path_check CHECK ((path = ANY (ARRAY['login-gamespy/lostpassword.aspx'::text, 'gamespyarcade/support/reqemail.asp'::text, 'login-gamespy/_master/_master_gamespyid/_css/gsid_controls.css'::text, 'login-gamespy/_omniture/s_code.js'::text])))
);

CREATE TABLE gamespy.account_web_queue (
    request_id bigint NOT NULL,
    user_id integer NOT NULL,
    requested_at timestamp with time zone DEFAULT now() NOT NULL
);

ALTER TABLE gamespy.account_web_queue ALTER COLUMN request_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.account_web_queue_request_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.account_web_reminders (
    user_id integer NOT NULL,
    next_allowed_at timestamp with time zone NOT NULL
);

CREATE TABLE gamespy.arcade_arena_endpoints (
    host text NOT NULL,
    ladder_id bigint NOT NULL,
    atlas_game_id integer,
    atlas_version bigint,
    atlas_category character varying(16),
    CONSTRAINT arcade_arena_endpoints_atlas_category_check CHECK (((atlas_category)::text = ANY ((ARRAY['Overall'::character varying, 'Ranked_1v1'::character varying, 'Ranked_2v2'::character varying])::text[]))),
    CONSTRAINT arcade_arena_endpoints_check CHECK ((num_nonnulls(atlas_game_id, atlas_version, atlas_category) = ANY (ARRAY[0, 3]))),
    CONSTRAINT arcade_arena_endpoints_host_check CHECK ((host = lower(host)))
);

CREATE TABLE gamespy.arcade_arena_ladders (
    ladder_id bigint NOT NULL,
    title text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT arcade_arena_ladders_ladder_id_check CHECK (((ladder_id >= 1) AND (ladder_id <= '4294967295'::bigint)))
);

CREATE TABLE gamespy.arcade_arena_members (
    team_id bigint NOT NULL,
    profileid integer NOT NULL
);

CREATE TABLE gamespy.arcade_arena_teams (
    team_id bigint NOT NULL,
    ladder_id bigint NOT NULL,
    owner_profileid integer NOT NULL,
    title text NOT NULL,
    rating bigint DEFAULT 0 NOT NULL,
    wins integer DEFAULT 0 NOT NULL
);

CREATE TABLE gamespy.arcade_crash_reports (
    id bigint NOT NULL,
    received_at timestamp with time zone DEFAULT now() NOT NULL,
    metadata jsonb NOT NULL,
    content_type text NOT NULL,
    body bytea NOT NULL,
    CONSTRAINT arcade_crash_reports_body_check CHECK ((octet_length(body) <= 8388608))
);

ALTER TABLE gamespy.arcade_crash_reports ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.arcade_crash_reports_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.arcade_documents (
    id bigint NOT NULL,
    host text NOT NULL,
    path text NOT NULL,
    query text DEFAULT ''::text NOT NULL,
    captured_at timestamp with time zone DEFAULT now() NOT NULL,
    content_type text NOT NULL,
    cache_control text DEFAULT 'no-cache'::text NOT NULL,
    body bytea NOT NULL,
    sha256 bytea GENERATED ALWAYS AS (sha256(body)) STORED,
    CONSTRAINT arcade_documents_body_check CHECK ((octet_length(body) <= 16777216)),
    CONSTRAINT arcade_documents_cache_control_check CHECK ((cache_control !~ '[[:cntrl:]]'::text)),
    CONSTRAINT arcade_documents_content_type_check CHECK ((content_type !~ '[[:cntrl:]]'::text)),
    CONSTRAINT arcade_documents_host_check CHECK (((host = lower(host)) AND ((octet_length(host) >= 1) AND (octet_length(host) <= 255)))),
    CONSTRAINT arcade_documents_path_check CHECK ((("left"(path, 1) = '/'::text) AND (octet_length(path) <= 1024)))
);

ALTER TABLE gamespy.arcade_documents ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.arcade_documents_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.arcade_file_publications (
    file_id integer NOT NULL,
    gamename text DEFAULT ''::text NOT NULL,
    title text NOT NULL,
    category text DEFAULT ''::text NOT NULL,
    summary text DEFAULT ''::text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    published_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE gamespy.arcade_profile_images (
    profile_id integer NOT NULL,
    public_path text NOT NULL,
    body bytea NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT arcade_profile_images_body_check CHECK ((octet_length(body) <= 2097152))
);

CREATE TABLE gamespy.arcade_service_files (
    service_key text NOT NULL,
    name text NOT NULL,
    display_order integer DEFAULT 0 NOT NULL,
    mandatory smallint DEFAULT 0 NOT NULL,
    download_time smallint DEFAULT 0 NOT NULL,
    content_type text DEFAULT 'application/octet-stream'::text NOT NULL,
    body bytea NOT NULL,
    md5 text NOT NULL,
    CONSTRAINT arcade_service_files_body_check CHECK ((octet_length(body) <= 16777216)),
    CONSTRAINT arcade_service_files_content_type_check CHECK ((content_type !~ '[[:cntrl:]]'::text)),
    CONSTRAINT arcade_service_files_download_time_check CHECK (((download_time >= 0) AND (download_time <= 255))),
    CONSTRAINT arcade_service_files_mandatory_check CHECK (((mandatory >= 0) AND (mandatory <= 255))),
    CONSTRAINT arcade_service_files_name_check CHECK ((((octet_length(name) >= 1) AND (octet_length(name) <= 512)) AND (name !~ '[[:cntrl:]=]'::text)))
);

CREATE TABLE gamespy.arcade_services (
    key text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    product_ids bigint[],
    distribution_ids bigint[] DEFAULT '{}'::bigint[] NOT NULL,
    feature_ids text[] DEFAULT '{}'::text[] NOT NULL,
    detection_modified bigint DEFAULT 0 NOT NULL,
    definition_modified bigint DEFAULT 0 NOT NULL,
    files_modified bigint DEFAULT 0 NOT NULL,
    detection jsonb DEFAULT '[]'::jsonb NOT NULL,
    definition jsonb DEFAULT '[]'::jsonb NOT NULL,
    file_set_version bigint DEFAULT 0 NOT NULL,
    CONSTRAINT arcade_services_definition_check CHECK ((jsonb_typeof(definition) = 'array'::text)),
    CONSTRAINT arcade_services_definition_modified_check CHECK ((definition_modified >= 0)),
    CONSTRAINT arcade_services_detection_check CHECK ((jsonb_typeof(detection) = 'array'::text)),
    CONSTRAINT arcade_services_detection_modified_check CHECK ((detection_modified >= 0)),
    CONSTRAINT arcade_services_file_set_version_check CHECK (((file_set_version >= 0) AND (file_set_version <= '4294967295'::bigint))),
    CONSTRAINT arcade_services_files_modified_check CHECK ((files_modified >= 0)),
    CONSTRAINT arcade_services_key_check CHECK ((key ~ '^[a-zA-Z0-9_+.-]{1,128}$'::text))
);

CREATE TABLE gamespy.arcade_user_files (
    profile_id integer NOT NULL,
    public_path text NOT NULL,
    body bytea NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT arcade_user_files_body_check CHECK ((octet_length(body) <= 65536))
);

CREATE TABLE gamespy.atlas_connections (
    id uuid NOT NULL,
    session_id uuid NOT NULL,
    profile_id integer NOT NULL,
    snapshot bytea,
    submitted_at timestamp with time zone
);

CREATE TABLE gamespy.atlas_sessions (
    id uuid NOT NULL,
    game_id integer NOT NULL,
    host_id integer NOT NULL,
    host_connection uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE gamespy.atlas_stat_queries (
    game_id integer NOT NULL,
    version bigint NOT NULL,
    query_id uuid NOT NULL,
    scope character varying(8) NOT NULL,
    category character varying(16) NOT NULL,
    CONSTRAINT atlas_stat_queries_category_check CHECK (((category)::text = ANY ((ARRAY['Overall'::character varying, 'Ranked_1v1'::character varying, 'Ranked_2v2'::character varying])::text[]))),
    CONSTRAINT atlas_stat_queries_scope_check CHECK (((scope)::text = ANY ((ARRAY['Game'::character varying, 'Player'::character varying, 'Team'::character varying])::text[])))
);

CREATE TABLE gamespy.atlas_statistics (
    game_id integer NOT NULL,
    version bigint NOT NULL,
    category character varying(16) NOT NULL,
    scope character varying(8) NOT NULL,
    owner_id bigint NOT NULL,
    played bigint DEFAULT 0 NOT NULL,
    wins bigint DEFAULT 0 NOT NULL,
    losses bigint DEFAULT 0 NOT NULL,
    draws bigint DEFAULT 0 NOT NULL,
    disconnects bigint DEFAULT 0 NOT NULL,
    desyncs bigint DEFAULT 0 NOT NULL,
    rating integer DEFAULT 1000 NOT NULL
);

CREATE TABLE gamespy.bfmc_clan_members (
    clanid integer NOT NULL,
    profileid integer NOT NULL,
    rank integer DEFAULT 2 NOT NULL,
    CONSTRAINT bfmc_clan_members_rank_check CHECK (((rank >= 0) AND (rank <= 2)))
);

CREATE TABLE gamespy.bfmc_clans (
    clanid integer NOT NULL,
    name text NOT NULL,
    tag text NOT NULL,
    homepage text DEFAULT ''::text NOT NULL,
    info text DEFAULT ''::text NOT NULL,
    region integer DEFAULT 1 NOT NULL,
    rating integer DEFAULT 0 NOT NULL,
    wins integer DEFAULT 0 NOT NULL,
    losses integer DEFAULT 0 NOT NULL,
    draws integer DEFAULT 0 NOT NULL,
    created_at bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL,
    CONSTRAINT bfmc_clans_region_check CHECK (((region >= 1) AND (region <= 3)))
);

ALTER TABLE gamespy.bfmc_clans ALTER COLUMN clanid ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME gamespy.bfmc_clans_clanid_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.bfmc_player_stats (
    profileid integer NOT NULL,
    score bigint DEFAULT 0 NOT NULL,
    rank bigint DEFAULT 1 NOT NULL,
    pph bigint DEFAULT 0 NOT NULL,
    kills bigint DEFAULT 0 NOT NULL,
    deaths bigint DEFAULT 0 NOT NULL,
    suicides bigint DEFAULT 0 NOT NULL,
    "time" bigint DEFAULT 0 NOT NULL,
    lavd bigint DEFAULT 0 NOT NULL,
    mavd bigint DEFAULT 0 NOT NULL,
    havd bigint DEFAULT 0 NOT NULL,
    hed bigint DEFAULT 0 NOT NULL,
    pld bigint DEFAULT 0 NOT NULL,
    bod bigint DEFAULT 0 NOT NULL,
    k1 bigint DEFAULT 0 NOT NULL,
    s1 bigint DEFAULT 0 NOT NULL,
    k2 bigint DEFAULT 0 NOT NULL,
    s2 bigint DEFAULT 0 NOT NULL,
    k3 bigint DEFAULT 0 NOT NULL,
    s3 bigint DEFAULT 0 NOT NULL,
    k4 bigint DEFAULT 0 NOT NULL,
    s4 bigint DEFAULT 0 NOT NULL,
    k5 bigint DEFAULT 0 NOT NULL,
    s5 bigint DEFAULT 0 NOT NULL,
    tk bigint DEFAULT 0 NOT NULL,
    medals bigint DEFAULT 0 NOT NULL,
    ttb bigint DEFAULT 0 NOT NULL,
    mv bigint DEFAULT 0 NOT NULL,
    ngp bigint DEFAULT 0 NOT NULL
);

CREATE TABLE gamespy.black_list (
    id integer NOT NULL,
    profile_id integer NOT NULL,
    target_id integer NOT NULL,
    namespace_id integer NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.black_list_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.black_list_id_seq OWNED BY gamespy.black_list.id;

CREATE TABLE gamespy.brigades_groups (
    brigade_id integer NOT NULL,
    game_id integer NOT NULL,
    name text NOT NULL,
    tag text NOT NULL,
    url text NOT NULL,
    creator_id integer NOT NULL,
    leader_id integer NOT NULL,
    recruiting integer NOT NULL,
    motd text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    disbanded_at timestamp with time zone,
    CONSTRAINT brigades_groups_recruiting_check CHECK (((recruiting >= 0) AND (recruiting <= 3)))
);

ALTER TABLE gamespy.brigades_groups ALTER COLUMN brigade_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.brigades_groups_brigade_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.brigades_history (
    entry_id integer NOT NULL,
    brigade_id integer NOT NULL,
    actor_id bigint NOT NULL,
    target_id bigint DEFAULT 0 NOT NULL,
    access_level integer NOT NULL,
    action text NOT NULL,
    notes text NOT NULL,
    actor_name text NOT NULL,
    target_name text NOT NULL,
    match_id bigint DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT brigades_history_access_level_check CHECK (((access_level >= 1) AND (access_level <= 31)))
);

ALTER TABLE gamespy.brigades_history ALTER COLUMN entry_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.brigades_history_entry_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.brigades_members (
    member_id integer NOT NULL,
    brigade_id integer NOT NULL,
    role_id integer NOT NULL,
    profile_id integer NOT NULL,
    nickname text NOT NULL,
    title text DEFAULT ''::text NOT NULL,
    status integer NOT NULL,
    added_at timestamp with time zone DEFAULT now() NOT NULL
);

ALTER TABLE gamespy.brigades_members ALTER COLUMN member_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.brigades_members_member_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.brigades_messages (
    message_id integer NOT NULL,
    brigade_id integer NOT NULL,
    sender_id integer NOT NULL,
    recipient_id integer NOT NULL,
    body text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

ALTER TABLE gamespy.brigades_messages ALTER COLUMN message_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.brigades_messages_message_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.brigades_roles (
    brigade_id integer NOT NULL,
    role_id integer NOT NULL,
    name text NOT NULL,
    is_default boolean DEFAULT false NOT NULL,
    entitlements integer[] DEFAULT '{}'::integer[] NOT NULL
);

CREATE TABLE gamespy.direct2game_accounts (
    profile_id integer NOT NULL,
    game_id bigint NOT NULL,
    account_id integer NOT NULL,
    label text NOT NULL,
    expires_at timestamp with time zone DEFAULT '2038-01-19 11:14:07+08'::timestamp with time zone NOT NULL,
    valid boolean DEFAULT true NOT NULL,
    is_default boolean DEFAULT false NOT NULL,
    status_code integer DEFAULT 1 NOT NULL,
    CONSTRAINT direct2game_accounts_account_id_check CHECK (((account_id >= 0) AND (account_id <= 2147483646))),
    CONSTRAINT direct2game_accounts_status_code_check CHECK ((status_code = ANY (ARRAY[1, 60, 61, 63])))
);

CREATE TABLE gamespy.direct2game_downloads (
    game_id bigint NOT NULL,
    item_id bigint NOT NULL,
    download_url_id bigint NOT NULL,
    file_id bigint NOT NULL,
    sequence integer DEFAULT 1 NOT NULL,
    name text NOT NULL,
    asset_type text DEFAULT ''::text NOT NULL,
    version real NOT NULL,
    url text NOT NULL,
    headers jsonb DEFAULT '{}'::jsonb NOT NULL,
    requirement text DEFAULT 'OPTIONAL'::text NOT NULL,
    CONSTRAINT direct2game_downloads_download_url_id_check CHECK (((download_url_id >= 0) AND (download_url_id <= '4294967295'::bigint))),
    CONSTRAINT direct2game_downloads_file_id_check CHECK (((file_id >= 0) AND (file_id <= '4294967295'::bigint))),
    CONSTRAINT direct2game_downloads_headers_check CHECK ((jsonb_typeof(headers) = 'object'::text)),
    CONSTRAINT direct2game_downloads_requirement_check CHECK ((requirement = ANY (ARRAY['FORCED'::text, 'MANDATORY'::text, 'OPTIONAL'::text]))),
    CONSTRAINT direct2game_downloads_sequence_check CHECK ((sequence >= 0)),
    CONSTRAINT direct2game_downloads_version_check CHECK (((version >= (0)::double precision) AND (version < 'Infinity'::real)))
);

CREATE TABLE gamespy.direct2game_entitlements (
    profile_id integer NOT NULL,
    game_id bigint NOT NULL,
    item_id bigint NOT NULL,
    quantity bigint DEFAULT 1 NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    licenses jsonb DEFAULT '{}'::jsonb NOT NULL,
    included_items bigint[] DEFAULT '{}'::bigint[] NOT NULL,
    activation_code text,
    CONSTRAINT direct2game_entitlements_licenses_check CHECK ((jsonb_typeof(licenses) = 'object'::text)),
    CONSTRAINT direct2game_entitlements_quantity_check CHECK (((quantity >= 1) AND (quantity <= '4294967295'::bigint)))
);

CREATE TABLE gamespy.direct2game_items (
    game_id bigint NOT NULL,
    version bigint NOT NULL,
    region character varying(32) DEFAULT ''::character varying NOT NULL,
    access_token character varying(256) DEFAULT ''::character varying NOT NULL,
    item_id bigint NOT NULL,
    external_id text DEFAULT ''::text NOT NULL,
    name text NOT NULL,
    price_cents bigint DEFAULT 0 NOT NULL,
    tax_cents bigint DEFAULT 0 NOT NULL,
    culture_code character varying(32) DEFAULT ''::character varying NOT NULL,
    currency_code character varying(16) DEFAULT ''::character varying NOT NULL,
    release_date timestamp with time zone DEFAULT now() NOT NULL,
    file_size_bytes bigint DEFAULT 0 NOT NULL,
    publisher text DEFAULT ''::text NOT NULL,
    developer text DEFAULT ''::text NOT NULL,
    summary text DEFAULT ''::text NOT NULL,
    package_id bigint,
    categories text[] DEFAULT '{}'::text[] NOT NULL,
    images text[] DEFAULT '{}'::text[] NOT NULL,
    extensions jsonb DEFAULT '{}'::jsonb NOT NULL,
    CONSTRAINT direct2game_items_extensions_check CHECK ((jsonb_typeof(extensions) = 'object'::text)),
    CONSTRAINT direct2game_items_file_size_bytes_check CHECK ((file_size_bytes >= 0)),
    CONSTRAINT direct2game_items_item_id_check CHECK (((item_id >= 0) AND (item_id <= '4294967295'::bigint))),
    CONSTRAINT direct2game_items_package_id_check CHECK (((package_id >= 0) AND (package_id <= '4294967295'::bigint))),
    CONSTRAINT direct2game_items_price_cents_check CHECK ((price_cents >= 0)),
    CONSTRAINT direct2game_items_tax_cents_check CHECK ((tax_cents >= 0))
);

CREATE TABLE gamespy.direct2game_orders (
    root_order_id character varying(36) NOT NULL,
    profile_id integer NOT NULL,
    game_id bigint NOT NULL,
    quoted_at timestamp with time zone DEFAULT now() NOT NULL,
    quote jsonb NOT NULL,
    quote_status integer NOT NULL,
    line_status integer[] NOT NULL,
    purchase jsonb,
    purchased_at timestamp with time zone,
    purchase_status integer,
    owned_ids bigint[] DEFAULT '{}'::bigint[] NOT NULL,
    CONSTRAINT direct2game_orders_check CHECK (((purchase IS NULL) = (purchased_at IS NULL))),
    CONSTRAINT direct2game_orders_check1 CHECK (((purchase IS NULL) = (purchase_status IS NULL))),
    CONSTRAINT direct2game_orders_check2 CHECK (((cardinality(owned_ids) = 0) OR (NOT (purchase_status IS DISTINCT FROM 1))))
);

CREATE VIEW gamespy.direct2game_owned AS
 SELECT DISTINCT profile_id,
    game_id,
    unnest(owned_ids) AS item_id
   FROM gamespy.direct2game_orders
  WHERE (purchase_status = 1);

CREATE TABLE gamespy.direct2game_stores (
    game_id bigint NOT NULL,
    version bigint NOT NULL,
    region character varying(32) DEFAULT ''::character varying NOT NULL,
    access_token character varying(256) DEFAULT ''::character varying NOT NULL,
    status_id integer DEFAULT 10 NOT NULL,
    extensions jsonb DEFAULT '{}'::jsonb NOT NULL,
    CONSTRAINT direct2game_stores_extensions_check CHECK ((jsonb_typeof(extensions) = 'object'::text)),
    CONSTRAINT direct2game_stores_game_id_check CHECK (((game_id >= 0) AND (game_id <= '4294967295'::bigint))),
    CONSTRAINT direct2game_stores_status_id_check CHECK ((status_id >= 0)),
    CONSTRAINT direct2game_stores_version_check CHECK (((version >= 0) AND (version <= '4294967295'::bigint)))
);

CREATE TABLE gamespy.friend_list (
    id integer NOT NULL,
    profile_id integer NOT NULL,
    target_id integer NOT NULL,
    namespace_id integer NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.friend_list_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.friend_list_id_seq OWNED BY gamespy.friend_list.id;

CREATE TABLE gamespy.friend_request (
    id integer NOT NULL,
    sender_profile_id integer NOT NULL,
    receiver_profile_id integer NOT NULL,
    namespace_id integer NOT NULL,
    reason character varying NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.friend_request_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.friend_request_id_seq OWNED BY gamespy.friend_request.id;

CREATE TABLE gamespy.game_server_caches (
    id integer NOT NULL,
    instant_key character varying(10),
    server_id uuid NOT NULL,
    host_ip_address inet NOT NULL,
    game_name character varying NOT NULL,
    query_report_port integer NOT NULL,
    status smallint NOT NULL,
    data jsonb DEFAULT '{}'::jsonb NOT NULL,
    available boolean,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.game_server_caches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.game_server_caches_id_seq OWNED BY gamespy.game_server_caches.id;

CREATE TABLE gamespy.game_status_snapshot (
    id integer NOT NULL,
    connection_id integer NOT NULL,
    session_key text NOT NULL,
    game_name text NOT NULL,
    game_data jsonb NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.game_status_snapshot_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.game_status_snapshot_id_seq OWNED BY gamespy.game_status_snapshot.id;

CREATE TABLE gamespy.games (
    game_id integer NOT NULL,
    game_name character varying NOT NULL,
    secret_key character varying,
    description character varying(4095) NOT NULL,
    disabled boolean DEFAULT false NOT NULL
);

CREATE TABLE gamespy.gcd_key_sessions (
    key_id integer NOT NULL,
    product_id bigint NOT NULL,
    owner_ip character varying(15) NOT NULL,
    owner_port integer NOT NULL,
    user_ip bigint NOT NULL,
    session_key bigint NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    challenge_id bigint,
    frontend_id uuid,
    pending_until timestamp with time zone,
    pending json
);

CREATE TABLE gamespy.gcd_keys (
    id integer NOT NULL,
    product_id bigint NOT NULL,
    cd_key text,
    key_hash character varying(32) NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT gcd_keys_cd_key_check CHECK ((cd_key <> ''::text)),
    CONSTRAINT gcd_keys_product_id_check CHECK (((product_id >= '-1'::integer) AND (product_id <= '4294967295'::bigint)))
);

CREATE SEQUENCE gamespy.gcd_keys_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.gcd_keys_id_seq OWNED BY gamespy.gcd_keys.id;

CREATE TABLE gamespy.grouplist (
    group_id integer NOT NULL,
    game_id integer NOT NULL,
    room_name text NOT NULL
);

CREATE TABLE gamespy.init_packet_caches (
    id integer NOT NULL,
    cookie bigint NOT NULL,
    server_id uuid NOT NULL,
    version integer NOT NULL,
    port_type smallint NOT NULL,
    client_index smallint NOT NULL,
    game_name character varying,
    use_game_port boolean NOT NULL,
    public_ip character varying NOT NULL,
    public_port integer NOT NULL,
    private_ip character varying NOT NULL,
    private_port integer NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.init_packet_caches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.init_packet_caches_id_seq OWNED BY gamespy.init_packet_caches.id;

CREATE TABLE gamespy.login_tickets (
    ticket_hash text NOT NULL,
    profile_id integer NOT NULL,
    expires_at timestamp with time zone NOT NULL
);

CREATE TABLE gamespy.messages (
    id integer NOT NULL,
    namespace_id integer NOT NULL,
    type integer,
    from_user_id integer NOT NULL,
    to_user_id integer NOT NULL,
    date timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    message text NOT NULL
);

CREATE SEQUENCE gamespy.messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.messages_id_seq OWNED BY gamespy.messages.id;

CREATE TABLE gamespy.nat_result_caches (
    id integer NOT NULL,
    cookie bigint NOT NULL,
    public_ip inet NOT NULL,
    private_ip inet NOT NULL,
    is_success boolean NOT NULL,
    port_mapping_scheme smallint NOT NULL,
    nat_type smallint NOT NULL,
    port_type smallint NOT NULL,
    client_index smallint NOT NULL,
    game_name character varying NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.nat_result_caches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.nat_result_caches_id_seq OWNED BY gamespy.nat_result_caches.id;

CREATE TABLE gamespy.partner (
    partner_id integer NOT NULL,
    partner_name character varying NOT NULL
);

CREATE TABLE gamespy.partner_accounts (
    issuer character varying(96) NOT NULL,
    partner_id integer NOT NULL,
    account_key character varying(128) NOT NULL,
    user_id integer NOT NULL
);

CREATE SEQUENCE gamespy.partner_partner_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.partner_partner_id_seq OWNED BY gamespy.partner.partner_id;

CREATE TABLE gamespy.partner_profiles (
    issuer character varying(96) NOT NULL,
    partner_id integer NOT NULL,
    account_key character varying(128) NOT NULL,
    namespace_id integer NOT NULL,
    profile_key character varying(96) NOT NULL,
    profile_id integer NOT NULL
);

CREATE TABLE gamespy.peerchat_relay_allocations (
    channel text NOT NULL,
    allocation text NOT NULL,
    expires_at timestamp with time zone NOT NULL
);

CREATE TABLE gamespy.profiles (
    id integer NOT NULL,
    user_id integer NOT NULL,
    nick character varying NOT NULL,
    server_flag integer DEFAULT 0 NOT NULL,
    status smallint DEFAULT 0 NOT NULL,
    status_string character varying DEFAULT 'I love UniSpy'::character varying NOT NULL,
    extra_info jsonb DEFAULT '{}'::jsonb NOT NULL
);

CREATE SEQUENCE gamespy.profiles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.profiles_id_seq OWNED BY gamespy.profiles.id;

CREATE TABLE gamespy.pstorage (
    id integer NOT NULL,
    profile_id integer NOT NULL,
    persist_type integer NOT NULL,
    data_index integer NOT NULL,
    data character varying NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.pstorage_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.pstorage_id_seq OWNED BY gamespy.pstorage.id;

CREATE TABLE gamespy.pt_current_versions (
    product_id integer NOT NULL,
    distribution_id integer DEFAULT 0 NOT NULL,
    any_distribution boolean DEFAULT false NOT NULL,
    version_unique_id text NOT NULL,
    CONSTRAINT pt_current_versions_check CHECK (((NOT any_distribution) OR (distribution_id = 0)))
);

CREATE TABLE gamespy.pt_distributions (
    product_id integer NOT NULL,
    distribution_id integer NOT NULL,
    display_name text DEFAULT ''::text NOT NULL,
    first_seen bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL,
    last_seen bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL
);

CREATE TABLE gamespy.pt_file_mirrors (
    file_id integer NOT NULL,
    gamename text DEFAULT ''::text NOT NULL,
    display_order integer NOT NULL,
    name text NOT NULL,
    url text NOT NULL
);

CREATE TABLE gamespy.pt_files (
    file_id integer NOT NULL,
    gamename text DEFAULT ''::text NOT NULL,
    description text NOT NULL,
    size text NOT NULL
);

CREATE TABLE gamespy.pt_patch_routes (
    route_id bigint NOT NULL,
    product_id integer NOT NULL,
    distribution_id integer DEFAULT 0 NOT NULL,
    any_distribution boolean DEFAULT false NOT NULL,
    start_version text DEFAULT ''::text NOT NULL,
    any_start_version boolean DEFAULT false NOT NULL,
    end_version text NOT NULL,
    mandatory boolean DEFAULT false NOT NULL,
    file_id integer,
    download_url text,
    enabled boolean DEFAULT true NOT NULL
);

ALTER TABLE gamespy.pt_patch_routes ALTER COLUMN route_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME gamespy.pt_patch_routes_route_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.pt_products (
    product_id integer NOT NULL,
    gamename text DEFAULT ''::text NOT NULL,
    display_name text DEFAULT ''::text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    first_seen bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL,
    last_seen bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL
);

CREATE TABLE gamespy.pt_subscriptions (
    user_id integer NOT NULL,
    tier integer DEFAULT 0 NOT NULL,
    capabilities text[] DEFAULT '{}'::text[] NOT NULL,
    feature_ids bigint[] DEFAULT '{}'::bigint[] NOT NULL,
    server_feature_ids bigint[] DEFAULT '{}'::bigint[] NOT NULL,
    expires_at timestamp with time zone,
    CONSTRAINT pt_subscriptions_check CHECK ((server_feature_ids <@ feature_ids)),
    CONSTRAINT pt_subscriptions_check1 CHECK (((cardinality(feature_ids) <= 4096) AND (cardinality(server_feature_ids) <= 4096))),
    CONSTRAINT pt_subscriptions_feature_ids_check CHECK (((0 <= ALL (feature_ids)) AND ('4294967295'::bigint >= ALL (feature_ids)))),
    CONSTRAINT pt_subscriptions_tier_check CHECK (((tier >= 0) AND (tier <= 65535)))
);

CREATE TABLE gamespy.pt_usage_events (
    event_id bigint NOT NULL,
    user_id integer,
    product_id integer NOT NULL,
    version_unique_id text NOT NULL,
    distribution_id integer NOT NULL,
    unique_id text,
    gamename text,
    created_at bigint NOT NULL,
    event_kind text NOT NULL,
    CONSTRAINT pt_usage_events_event_kind_check CHECK ((event_kind = ANY (ARRAY['install'::text, 'upgrade'::text, 'use'::text])))
);

ALTER TABLE gamespy.pt_usage_events ALTER COLUMN event_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME gamespy.pt_usage_events_event_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE gamespy.pt_usage_hourly (
    bucket_start bigint NOT NULL,
    product_id integer NOT NULL,
    version_unique_id text NOT NULL,
    distribution_id integer NOT NULL,
    installs bigint DEFAULT 0 NOT NULL,
    upgrades bigint DEFAULT 0 NOT NULL,
    uses bigint DEFAULT 0 NOT NULL
);

CREATE TABLE gamespy.pt_usage_state (
    product_id integer NOT NULL,
    user_identity text NOT NULL,
    current_version text NOT NULL,
    current_distribution_id integer NOT NULL,
    first_seen bigint NOT NULL,
    last_seen bigint NOT NULL
);

CREATE TABLE gamespy.pt_versions (
    product_id integer NOT NULL,
    version_unique_id text NOT NULL,
    display_name text NOT NULL,
    internal boolean DEFAULT false NOT NULL,
    first_seen bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL,
    last_seen bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL
);

CREATE TABLE gamespy.relay_server_caches (
    id integer NOT NULL,
    server_id uuid NOT NULL,
    public_ip character varying NOT NULL,
    public_port integer NOT NULL,
    client_count integer NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE SEQUENCE gamespy.relay_server_caches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.relay_server_caches_id_seq OWNED BY gamespy.relay_server_caches.id;

CREATE TABLE gamespy.sake_files (
    id integer NOT NULL,
    game_id integer NOT NULL,
    owner_id integer NOT NULL,
    file_name character varying(255),
    media_type character varying(127) NOT NULL,
    payload bytea NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE SEQUENCE gamespy.sake_files_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.sake_files_id_seq OWNED BY gamespy.sake_files.id;

CREATE TABLE gamespy.sake_ratings (
    record_id integer NOT NULL,
    profile_id integer NOT NULL,
    rating smallint NOT NULL,
    CONSTRAINT sake_ratings_rating_check CHECK (((rating >= 0) AND (rating <= 255)))
);

CREATE TABLE gamespy.sake_table_policies (
    game_id integer NOT NULL,
    table_id character varying NOT NULL,
    limit_per_owner integer DEFAULT 0 NOT NULL,
    public_read boolean DEFAULT false NOT NULL,
    rateable boolean DEFAULT true NOT NULL,
    allow_create boolean DEFAULT true NOT NULL,
    owner_update boolean DEFAULT true NOT NULL,
    owner_delete boolean DEFAULT true NOT NULL,
    CONSTRAINT sake_table_policies_limit_per_owner_check CHECK ((limit_per_owner >= 0))
);

CREATE TABLE gamespy.sakestorage (
    game_id integer,
    owner_id integer,
    lock_digest text,
    lock_until timestamp with time zone,
    id integer NOT NULL,
    table_id character varying NOT NULL,
    record jsonb NOT NULL
);

CREATE SEQUENCE gamespy.sakestorage_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.sakestorage_id_seq OWNED BY gamespy.sakestorage.id;

CREATE TABLE gamespy.stats_processors (
    game_name text NOT NULL,
    package text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT stats_processors_package_check CHECK ((package = ANY (ARRAY['st_highscore'::text, 'st_rank'::text, 'thug'::text, 'thug2'::text])))
);

CREATE TABLE gamespy.stats_scores (
    game_name text NOT NULL,
    category integer NOT NULL,
    profile_id integer NOT NULL,
    values_json jsonb NOT NULL
);

CREATE TABLE gamespy.subprofiles (
    id integer NOT NULL,
    profile_id integer NOT NULL,
    unique_nick character varying,
    namespace_id integer DEFAULT 0 NOT NULL,
    partner_id integer DEFAULT 0 NOT NULL,
    product_id integer,
    game_name text,
    cd_key_enc character varying,
    firewall smallint DEFAULT 0 NOT NULL,
    port integer DEFAULT 0 NOT NULL,
    auth_token character varying,
    session_key character varying
);

CREATE SEQUENCE gamespy.subprofiles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.subprofiles_id_seq OWNED BY gamespy.subprofiles.id;

CREATE TABLE gamespy.users (
    id integer NOT NULL,
    email character varying NOT NULL,
    password character varying NOT NULL,
    email_verified boolean DEFAULT true NOT NULL,
    last_ip inet,
    last_online timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    created_date timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    banned boolean DEFAULT false NOT NULL,
    deleted boolean DEFAULT false NOT NULL
);

CREATE SEQUENCE gamespy.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE gamespy.users_id_seq OWNED BY gamespy.users.id;

CREATE TABLE gamespy.web_sessions (
    digest text NOT NULL,
    game_id integer NOT NULL,
    profile_id integer NOT NULL,
    expires_at timestamp with time zone DEFAULT (now() + '1 day'::interval) NOT NULL
);

ALTER TABLE ONLY gamespy.black_list ALTER COLUMN id SET DEFAULT nextval('gamespy.black_list_id_seq'::regclass);

ALTER TABLE ONLY gamespy.friend_list ALTER COLUMN id SET DEFAULT nextval('gamespy.friend_list_id_seq'::regclass);

ALTER TABLE ONLY gamespy.friend_request ALTER COLUMN id SET DEFAULT nextval('gamespy.friend_request_id_seq'::regclass);

ALTER TABLE ONLY gamespy.game_server_caches ALTER COLUMN id SET DEFAULT nextval('gamespy.game_server_caches_id_seq'::regclass);

ALTER TABLE ONLY gamespy.game_status_snapshot ALTER COLUMN id SET DEFAULT nextval('gamespy.game_status_snapshot_id_seq'::regclass);

ALTER TABLE ONLY gamespy.gcd_keys ALTER COLUMN id SET DEFAULT nextval('gamespy.gcd_keys_id_seq'::regclass);

ALTER TABLE ONLY gamespy.init_packet_caches ALTER COLUMN id SET DEFAULT nextval('gamespy.init_packet_caches_id_seq'::regclass);

ALTER TABLE ONLY gamespy.messages ALTER COLUMN id SET DEFAULT nextval('gamespy.messages_id_seq'::regclass);

ALTER TABLE ONLY gamespy.nat_result_caches ALTER COLUMN id SET DEFAULT nextval('gamespy.nat_result_caches_id_seq'::regclass);

ALTER TABLE ONLY gamespy.partner ALTER COLUMN partner_id SET DEFAULT nextval('gamespy.partner_partner_id_seq'::regclass);

ALTER TABLE ONLY gamespy.profiles ALTER COLUMN id SET DEFAULT nextval('gamespy.profiles_id_seq'::regclass);

ALTER TABLE ONLY gamespy.pstorage ALTER COLUMN id SET DEFAULT nextval('gamespy.pstorage_id_seq'::regclass);

ALTER TABLE ONLY gamespy.relay_server_caches ALTER COLUMN id SET DEFAULT nextval('gamespy.relay_server_caches_id_seq'::regclass);

ALTER TABLE ONLY gamespy.sake_files ALTER COLUMN id SET DEFAULT nextval('gamespy.sake_files_id_seq'::regclass);

ALTER TABLE ONLY gamespy.sakestorage ALTER COLUMN id SET DEFAULT nextval('gamespy.sakestorage_id_seq'::regclass);

ALTER TABLE ONLY gamespy.subprofiles ALTER COLUMN id SET DEFAULT nextval('gamespy.subprofiles_id_seq'::regclass);

ALTER TABLE ONLY gamespy.users ALTER COLUMN id SET DEFAULT nextval('gamespy.users_id_seq'::regclass);

ALTER TABLE ONLY gamespy.account_web_limits
    ADD CONSTRAINT account_web_limits_pkey PRIMARY KEY (client);

ALTER TABLE ONLY gamespy.account_web_pages
    ADD CONSTRAINT account_web_pages_pkey PRIMARY KEY (path);

ALTER TABLE ONLY gamespy.account_web_queue
    ADD CONSTRAINT account_web_queue_pkey PRIMARY KEY (request_id);

ALTER TABLE ONLY gamespy.account_web_reminders
    ADD CONSTRAINT account_web_reminders_pkey PRIMARY KEY (user_id);

ALTER TABLE ONLY gamespy.arcade_arena_endpoints
    ADD CONSTRAINT arcade_arena_endpoints_pkey PRIMARY KEY (host, ladder_id);

ALTER TABLE ONLY gamespy.arcade_arena_ladders
    ADD CONSTRAINT arcade_arena_ladders_pkey PRIMARY KEY (ladder_id);

ALTER TABLE ONLY gamespy.arcade_arena_members
    ADD CONSTRAINT arcade_arena_members_pkey PRIMARY KEY (team_id, profileid);

ALTER TABLE ONLY gamespy.arcade_arena_teams
    ADD CONSTRAINT arcade_arena_teams_pkey PRIMARY KEY (team_id);

ALTER TABLE ONLY gamespy.arcade_crash_reports
    ADD CONSTRAINT arcade_crash_reports_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.arcade_documents
    ADD CONSTRAINT arcade_documents_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.arcade_file_publications
    ADD CONSTRAINT arcade_file_publications_pkey PRIMARY KEY (file_id, gamename);

ALTER TABLE ONLY gamespy.arcade_profile_images
    ADD CONSTRAINT arcade_profile_images_pkey PRIMARY KEY (public_path);

ALTER TABLE ONLY gamespy.arcade_service_files
    ADD CONSTRAINT arcade_service_files_pkey PRIMARY KEY (service_key, name);

ALTER TABLE ONLY gamespy.arcade_services
    ADD CONSTRAINT arcade_services_pkey PRIMARY KEY (key);

ALTER TABLE ONLY gamespy.arcade_user_files
    ADD CONSTRAINT arcade_user_files_pkey PRIMARY KEY (public_path);

ALTER TABLE ONLY gamespy.atlas_connections
    ADD CONSTRAINT atlas_connections_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.atlas_connections
    ADD CONSTRAINT atlas_connections_session_id_profile_id_key UNIQUE (session_id, profile_id);

ALTER TABLE ONLY gamespy.atlas_sessions
    ADD CONSTRAINT atlas_sessions_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.atlas_stat_queries
    ADD CONSTRAINT atlas_stat_queries_pkey PRIMARY KEY (game_id, version, query_id);

ALTER TABLE ONLY gamespy.atlas_statistics
    ADD CONSTRAINT atlas_statistics_pkey PRIMARY KEY (game_id, version, category, scope, owner_id);

ALTER TABLE ONLY gamespy.bfmc_clan_members
    ADD CONSTRAINT bfmc_clan_members_pkey PRIMARY KEY (clanid, profileid);

ALTER TABLE ONLY gamespy.bfmc_clan_members
    ADD CONSTRAINT bfmc_clan_members_profileid_key UNIQUE (profileid);

ALTER TABLE ONLY gamespy.bfmc_clans
    ADD CONSTRAINT bfmc_clans_name_key UNIQUE (name);

ALTER TABLE ONLY gamespy.bfmc_clans
    ADD CONSTRAINT bfmc_clans_pkey PRIMARY KEY (clanid);

ALTER TABLE ONLY gamespy.bfmc_clans
    ADD CONSTRAINT bfmc_clans_tag_key UNIQUE (tag);

ALTER TABLE ONLY gamespy.bfmc_player_stats
    ADD CONSTRAINT bfmc_player_stats_pkey PRIMARY KEY (profileid);

ALTER TABLE ONLY gamespy.black_list
    ADD CONSTRAINT black_list_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.brigades_groups
    ADD CONSTRAINT brigades_groups_pkey PRIMARY KEY (brigade_id);

ALTER TABLE ONLY gamespy.brigades_history
    ADD CONSTRAINT brigades_history_pkey PRIMARY KEY (entry_id);

ALTER TABLE ONLY gamespy.brigades_members
    ADD CONSTRAINT brigades_members_brigade_id_profile_id_key UNIQUE (brigade_id, profile_id);

ALTER TABLE ONLY gamespy.brigades_members
    ADD CONSTRAINT brigades_members_pkey PRIMARY KEY (member_id);

ALTER TABLE ONLY gamespy.brigades_messages
    ADD CONSTRAINT brigades_messages_pkey PRIMARY KEY (message_id);

ALTER TABLE ONLY gamespy.brigades_roles
    ADD CONSTRAINT brigades_roles_pkey PRIMARY KEY (brigade_id, role_id);

ALTER TABLE ONLY gamespy.direct2game_accounts
    ADD CONSTRAINT direct2game_accounts_pkey PRIMARY KEY (profile_id, game_id, account_id);

ALTER TABLE ONLY gamespy.direct2game_downloads
    ADD CONSTRAINT direct2game_downloads_game_id_file_id_key UNIQUE (game_id, file_id);

ALTER TABLE ONLY gamespy.direct2game_downloads
    ADD CONSTRAINT direct2game_downloads_pkey PRIMARY KEY (game_id, item_id, download_url_id);

ALTER TABLE ONLY gamespy.direct2game_entitlements
    ADD CONSTRAINT direct2game_entitlements_pkey PRIMARY KEY (profile_id, game_id, item_id);

ALTER TABLE ONLY gamespy.direct2game_items
    ADD CONSTRAINT direct2game_items_game_id_package_id_key UNIQUE (game_id, package_id);

ALTER TABLE ONLY gamespy.direct2game_items
    ADD CONSTRAINT direct2game_items_pkey PRIMARY KEY (game_id, item_id);

ALTER TABLE ONLY gamespy.direct2game_orders
    ADD CONSTRAINT direct2game_orders_pkey PRIMARY KEY (root_order_id);

ALTER TABLE ONLY gamespy.direct2game_stores
    ADD CONSTRAINT direct2game_stores_pkey PRIMARY KEY (game_id, version, region, access_token);

ALTER TABLE ONLY gamespy.friend_list
    ADD CONSTRAINT friend_list_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.friend_request
    ADD CONSTRAINT friend_request_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.game_server_caches
    ADD CONSTRAINT game_server_caches_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.game_status_snapshot
    ADD CONSTRAINT game_status_snapshot_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.games
    ADD CONSTRAINT games_pkey PRIMARY KEY (game_id);

ALTER TABLE ONLY gamespy.gcd_key_sessions
    ADD CONSTRAINT gcd_key_sessions_challenge_id_key UNIQUE (challenge_id);

ALTER TABLE ONLY gamespy.gcd_key_sessions
    ADD CONSTRAINT gcd_key_sessions_pkey PRIMARY KEY (key_id, product_id);

ALTER TABLE ONLY gamespy.gcd_keys
    ADD CONSTRAINT gcd_keys_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.gcd_keys
    ADD CONSTRAINT gcd_keys_product_id_key_hash_key UNIQUE (product_id, key_hash);

ALTER TABLE ONLY gamespy.grouplist
    ADD CONSTRAINT grouplist_pkey PRIMARY KEY (group_id);

ALTER TABLE ONLY gamespy.init_packet_caches
    ADD CONSTRAINT init_packet_caches_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.login_tickets
    ADD CONSTRAINT login_tickets_pkey PRIMARY KEY (ticket_hash);

ALTER TABLE ONLY gamespy.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.nat_result_caches
    ADD CONSTRAINT nat_result_caches_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.partner_accounts
    ADD CONSTRAINT partner_accounts_pkey PRIMARY KEY (issuer, partner_id, account_key);

ALTER TABLE ONLY gamespy.partner_accounts
    ADD CONSTRAINT partner_accounts_user_id_key UNIQUE (user_id);

ALTER TABLE ONLY gamespy.partner
    ADD CONSTRAINT partner_pkey PRIMARY KEY (partner_id);

ALTER TABLE ONLY gamespy.partner_profiles
    ADD CONSTRAINT partner_profiles_pkey PRIMARY KEY (issuer, partner_id, account_key, namespace_id, profile_key);

ALTER TABLE ONLY gamespy.partner_profiles
    ADD CONSTRAINT partner_profiles_profile_id_key UNIQUE (profile_id);

ALTER TABLE ONLY gamespy.peerchat_relay_allocations
    ADD CONSTRAINT peerchat_relay_allocations_pkey PRIMARY KEY (channel);

ALTER TABLE ONLY gamespy.profiles
    ADD CONSTRAINT profiles_nick_key UNIQUE (nick);

ALTER TABLE ONLY gamespy.profiles
    ADD CONSTRAINT profiles_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.pstorage
    ADD CONSTRAINT pstorage_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.pt_current_versions
    ADD CONSTRAINT pt_current_versions_pkey PRIMARY KEY (product_id, distribution_id, any_distribution);

ALTER TABLE ONLY gamespy.pt_distributions
    ADD CONSTRAINT pt_distributions_pkey PRIMARY KEY (product_id, distribution_id);

ALTER TABLE ONLY gamespy.pt_file_mirrors
    ADD CONSTRAINT pt_file_mirrors_pkey PRIMARY KEY (file_id, gamename, display_order);

ALTER TABLE ONLY gamespy.pt_files
    ADD CONSTRAINT pt_files_pkey PRIMARY KEY (file_id, gamename);

ALTER TABLE ONLY gamespy.pt_patch_routes
    ADD CONSTRAINT pt_patch_routes_pkey PRIMARY KEY (route_id);

ALTER TABLE ONLY gamespy.pt_patch_routes
    ADD CONSTRAINT pt_patch_routes_product_id_distribution_id_any_distribution_key UNIQUE (product_id, distribution_id, any_distribution, start_version, any_start_version, end_version);

ALTER TABLE ONLY gamespy.pt_products
    ADD CONSTRAINT pt_products_pkey PRIMARY KEY (product_id);

ALTER TABLE ONLY gamespy.pt_subscriptions
    ADD CONSTRAINT pt_subscriptions_pkey PRIMARY KEY (user_id);

ALTER TABLE ONLY gamespy.pt_usage_events
    ADD CONSTRAINT pt_usage_events_pkey PRIMARY KEY (event_id);

ALTER TABLE ONLY gamespy.pt_usage_hourly
    ADD CONSTRAINT pt_usage_hourly_pkey PRIMARY KEY (bucket_start, product_id, version_unique_id, distribution_id);

ALTER TABLE ONLY gamespy.pt_usage_state
    ADD CONSTRAINT pt_usage_state_pkey PRIMARY KEY (product_id, user_identity);

ALTER TABLE ONLY gamespy.pt_versions
    ADD CONSTRAINT pt_versions_pkey PRIMARY KEY (product_id, version_unique_id);

ALTER TABLE ONLY gamespy.relay_server_caches
    ADD CONSTRAINT relay_server_caches_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.sake_files
    ADD CONSTRAINT sake_files_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.sake_ratings
    ADD CONSTRAINT sake_ratings_pkey PRIMARY KEY (record_id, profile_id);

ALTER TABLE ONLY gamespy.sake_table_policies
    ADD CONSTRAINT sake_table_policies_pkey PRIMARY KEY (game_id, table_id);

ALTER TABLE ONLY gamespy.sakestorage
    ADD CONSTRAINT sakestorage_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.stats_processors
    ADD CONSTRAINT stats_processors_pkey PRIMARY KEY (game_name);

ALTER TABLE ONLY gamespy.stats_scores
    ADD CONSTRAINT stats_scores_pkey PRIMARY KEY (game_name, category, profile_id);

ALTER TABLE ONLY gamespy.subprofiles
    ADD CONSTRAINT subprofiles_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.users
    ADD CONSTRAINT users_email_key UNIQUE (email);

ALTER TABLE ONLY gamespy.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

ALTER TABLE ONLY gamespy.web_sessions
    ADD CONSTRAINT web_sessions_pkey PRIMARY KEY (digest);

CREATE INDEX account_web_limits_start_idx ON gamespy.account_web_limits USING btree (window_start);

CREATE INDEX account_web_queue_user_idx ON gamespy.account_web_queue USING btree (user_id);

CREATE INDEX arcade_arena_order ON gamespy.arcade_arena_teams USING btree (ladder_id, rating DESC, wins DESC);

CREATE INDEX arcade_document_lookup ON gamespy.arcade_documents USING btree (host, lower(rtrim(path, '/'::text)), md5(query), captured_at DESC);

CREATE UNIQUE INDEX arcade_file_name ON gamespy.arcade_service_files USING btree (service_key, lower(name));

CREATE UNIQUE INDEX arcade_service_key ON gamespy.arcade_services USING btree (lower(key));

CREATE UNIQUE INDEX bfmc_one_leader ON gamespy.bfmc_clan_members USING btree (clanid) WHERE (rank = 0);

CREATE INDEX bfmc_stats_rank ON gamespy.bfmc_player_stats USING btree (rank DESC, score DESC, pph DESC, profileid);

CREATE UNIQUE INDEX brigades_default_role ON gamespy.brigades_roles USING btree (brigade_id) WHERE is_default;

CREATE INDEX brigades_history_by_group ON gamespy.brigades_history USING btree (brigade_id, entry_id);

CREATE INDEX brigades_history_by_match ON gamespy.brigades_history USING btree (match_id) WHERE (match_id > 0);

CREATE INDEX brigades_members_by_profile ON gamespy.brigades_members USING btree (profile_id);

CREATE UNIQUE INDEX brigades_names ON gamespy.brigades_groups USING btree (game_id, lower(name)) WHERE (disbanded_at IS NULL);

CREATE UNIQUE INDEX brigades_tags ON gamespy.brigades_groups USING btree (game_id, lower(tag)) WHERE (disbanded_at IS NULL);

CREATE INDEX direct2game_catalog ON gamespy.direct2game_items USING btree (game_id, version, region, access_token);

CREATE INDEX direct2game_order_history ON gamespy.direct2game_orders USING btree (profile_id, game_id, purchased_at) WHERE (purchased_at IS NOT NULL);

CREATE INDEX direct2game_order_lookup ON gamespy.direct2game_orders USING btree (profile_id, game_id, quoted_at DESC);

CREATE INDEX gcd_expiry ON gamespy.gcd_key_sessions USING btree (expires_at);

CREATE INDEX gcd_owner ON gamespy.gcd_key_sessions USING btree (owner_ip, owner_port);

CREATE INDEX gcd_pending ON gamespy.gcd_key_sessions USING btree (frontend_id, pending_until);

CREATE INDEX login_tickets_expiry ON gamespy.login_tickets USING btree (expires_at);

CREATE UNIQUE INDEX partner_persona_unique ON gamespy.partner_profiles USING btree (issuer, partner_id, namespace_id, profile_key) WHERE ((profile_key)::text <> ''::text);

CREATE INDEX peerchat_relay_allocations_expiry ON gamespy.peerchat_relay_allocations USING btree (expires_at);

CREATE INDEX pt_routes_target ON gamespy.pt_patch_routes USING btree (product_id, end_version) WHERE enabled;

CREATE INDEX pt_usage_product ON gamespy.pt_usage_events USING btree (product_id, created_at);

CREATE INDEX pt_usage_version ON gamespy.pt_usage_events USING btree (product_id, version_unique_id, distribution_id, created_at);

CREATE INDEX sake_files_owner ON gamespy.sake_files USING btree (game_id, owner_id);

CREATE INDEX sake_owner ON gamespy.sakestorage USING btree (game_id, table_id, owner_id);

CREATE UNIQUE INDEX snapshot_stream_game ON gamespy.game_status_snapshot USING btree (((game_data ->> 'stream'::text)), game_name, session_key, connection_id);

CREATE INDEX web_session_expiry ON gamespy.web_sessions USING btree (expires_at);

ALTER TABLE ONLY gamespy.account_web_queue
    ADD CONSTRAINT account_web_queue_user_id_fkey FOREIGN KEY (user_id) REFERENCES gamespy.users(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.account_web_reminders
    ADD CONSTRAINT account_web_reminders_user_id_fkey FOREIGN KEY (user_id) REFERENCES gamespy.users(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_arena_endpoints
    ADD CONSTRAINT arcade_arena_endpoints_ladder_id_fkey FOREIGN KEY (ladder_id) REFERENCES gamespy.arcade_arena_ladders(ladder_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_arena_members
    ADD CONSTRAINT arcade_arena_members_team_id_fkey FOREIGN KEY (team_id) REFERENCES gamespy.arcade_arena_teams(team_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_arena_teams
    ADD CONSTRAINT arcade_arena_teams_ladder_id_fkey FOREIGN KEY (ladder_id) REFERENCES gamespy.arcade_arena_ladders(ladder_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_file_publications
    ADD CONSTRAINT arcade_file_publications_file_id_gamename_fkey FOREIGN KEY (file_id, gamename) REFERENCES gamespy.pt_files(file_id, gamename) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_profile_images
    ADD CONSTRAINT arcade_profile_images_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_service_files
    ADD CONSTRAINT arcade_service_files_service_key_fkey FOREIGN KEY (service_key) REFERENCES gamespy.arcade_services(key) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.arcade_user_files
    ADD CONSTRAINT arcade_user_files_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.atlas_connections
    ADD CONSTRAINT atlas_connections_session_id_fkey FOREIGN KEY (session_id) REFERENCES gamespy.atlas_sessions(id);

ALTER TABLE ONLY gamespy.bfmc_clan_members
    ADD CONSTRAINT bfmc_clan_members_clanid_fkey FOREIGN KEY (clanid) REFERENCES gamespy.bfmc_clans(clanid) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.bfmc_clan_members
    ADD CONSTRAINT bfmc_clan_members_profileid_fkey FOREIGN KEY (profileid) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.bfmc_player_stats
    ADD CONSTRAINT bfmc_player_stats_profileid_fkey FOREIGN KEY (profileid) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.black_list
    ADD CONSTRAINT black_list_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.brigades_groups
    ADD CONSTRAINT brigades_groups_creator_id_fkey FOREIGN KEY (creator_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.brigades_groups
    ADD CONSTRAINT brigades_groups_game_id_fkey FOREIGN KEY (game_id) REFERENCES gamespy.games(game_id);

ALTER TABLE ONLY gamespy.brigades_groups
    ADD CONSTRAINT brigades_groups_leader_id_fkey FOREIGN KEY (leader_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.brigades_history
    ADD CONSTRAINT brigades_history_brigade_id_fkey FOREIGN KEY (brigade_id) REFERENCES gamespy.brigades_groups(brigade_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.brigades_members
    ADD CONSTRAINT brigades_members_brigade_id_role_id_fkey FOREIGN KEY (brigade_id, role_id) REFERENCES gamespy.brigades_roles(brigade_id, role_id);

ALTER TABLE ONLY gamespy.brigades_members
    ADD CONSTRAINT brigades_members_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.brigades_messages
    ADD CONSTRAINT brigades_messages_brigade_id_fkey FOREIGN KEY (brigade_id) REFERENCES gamespy.brigades_groups(brigade_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.brigades_messages
    ADD CONSTRAINT brigades_messages_recipient_id_fkey FOREIGN KEY (recipient_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.brigades_messages
    ADD CONSTRAINT brigades_messages_sender_id_fkey FOREIGN KEY (sender_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.brigades_roles
    ADD CONSTRAINT brigades_roles_brigade_id_fkey FOREIGN KEY (brigade_id) REFERENCES gamespy.brigades_groups(brigade_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.direct2game_accounts
    ADD CONSTRAINT direct2game_accounts_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.direct2game_downloads
    ADD CONSTRAINT direct2game_downloads_game_id_item_id_fkey FOREIGN KEY (game_id, item_id) REFERENCES gamespy.direct2game_items(game_id, item_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.direct2game_entitlements
    ADD CONSTRAINT direct2game_entitlements_game_id_item_id_fkey FOREIGN KEY (game_id, item_id) REFERENCES gamespy.direct2game_items(game_id, item_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.direct2game_entitlements
    ADD CONSTRAINT direct2game_entitlements_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.direct2game_items
    ADD CONSTRAINT direct2game_items_game_id_version_region_access_token_fkey FOREIGN KEY (game_id, version, region, access_token) REFERENCES gamespy.direct2game_stores(game_id, version, region, access_token) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.direct2game_orders
    ADD CONSTRAINT direct2game_orders_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.friend_list
    ADD CONSTRAINT friend_list_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.friend_list
    ADD CONSTRAINT friend_list_target_id_fkey FOREIGN KEY (target_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.friend_request
    ADD CONSTRAINT friend_request_receiver_profile_id_fkey FOREIGN KEY (receiver_profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.friend_request
    ADD CONSTRAINT friend_request_sender_profile_id_fkey FOREIGN KEY (sender_profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.gcd_key_sessions
    ADD CONSTRAINT gcd_key_sessions_key_id_fkey FOREIGN KEY (key_id) REFERENCES gamespy.gcd_keys(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.grouplist
    ADD CONSTRAINT grouplist_game_id_fkey FOREIGN KEY (game_id) REFERENCES gamespy.games(game_id);

ALTER TABLE ONLY gamespy.partner_accounts
    ADD CONSTRAINT partner_accounts_user_id_fkey FOREIGN KEY (user_id) REFERENCES gamespy.users(id);

ALTER TABLE ONLY gamespy.partner_profiles
    ADD CONSTRAINT partner_profiles_issuer_partner_id_account_key_fkey FOREIGN KEY (issuer, partner_id, account_key) REFERENCES gamespy.partner_accounts(issuer, partner_id, account_key);

ALTER TABLE ONLY gamespy.partner_profiles
    ADD CONSTRAINT partner_profiles_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.profiles
    ADD CONSTRAINT profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES gamespy.users(id);

ALTER TABLE ONLY gamespy.pstorage
    ADD CONSTRAINT pstorage_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.pt_file_mirrors
    ADD CONSTRAINT pt_file_mirrors_file_id_gamename_fkey FOREIGN KEY (file_id, gamename) REFERENCES gamespy.pt_files(file_id, gamename) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.pt_subscriptions
    ADD CONSTRAINT pt_subscriptions_user_id_fkey FOREIGN KEY (user_id) REFERENCES gamespy.users(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.sake_files
    ADD CONSTRAINT sake_files_game_id_fkey FOREIGN KEY (game_id) REFERENCES gamespy.games(game_id);

ALTER TABLE ONLY gamespy.sake_files
    ADD CONSTRAINT sake_files_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES gamespy.profiles(id);

ALTER TABLE ONLY gamespy.sake_ratings
    ADD CONSTRAINT sake_ratings_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.sake_ratings
    ADD CONSTRAINT sake_ratings_record_id_fkey FOREIGN KEY (record_id) REFERENCES gamespy.sakestorage(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.sake_table_policies
    ADD CONSTRAINT sake_table_policies_game_id_fkey FOREIGN KEY (game_id) REFERENCES gamespy.games(game_id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.stats_scores
    ADD CONSTRAINT stats_scores_game_name_fkey FOREIGN KEY (game_name) REFERENCES gamespy.stats_processors(game_name) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.stats_scores
    ADD CONSTRAINT stats_scores_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.subprofiles
    ADD CONSTRAINT subprofiles_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id);

-- Statistics processors
INSERT INTO gamespy.stats_processors(game_name, package) VALUES
    ('st_highscore','st_highscore'), ('st_rank','st_rank'),
    ('thugpc','thug'), ('thug2pc','thug2');
