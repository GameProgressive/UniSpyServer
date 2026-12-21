CREATE SCHEMA common;

CREATE TABLE common.arcade_chatclubs (
    id bigint NOT NULL,
    profile_id integer NOT NULL,
    title text NOT NULL,
    private_password bytea,
    channel text GENERATED ALWAYS AS (((('#gsp!cc_'::text || (profile_id)::text) || '_'::text) || upper(lpad(to_hex((id & (16777215)::bigint)), 6, '0'::text)))) STORED
);

ALTER TABLE common.arcade_chatclubs ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME common.arcade_chatclubs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE common.broker_events (
    id uuid NOT NULL,
    topic text NOT NULL,
    payload text NOT NULL,
    expires_at timestamp with time zone DEFAULT (clock_timestamp() + '00:05:00'::interval) NOT NULL
);

CREATE TABLE common.chat_channel_caches (
    channel_name character varying NOT NULL,
    server_id uuid NOT NULL,
    creator character varying,
    game_name character varying NOT NULL,
    room_name character varying NOT NULL,
    topic character varying,
    password character varying,
    grant_envelope text,
    group_id integer NOT NULL,
    max_num_user integer NOT NULL,
    key_values jsonb DEFAULT '{}'::jsonb NOT NULL,
    invitations jsonb DEFAULT '[]'::jsonb NOT NULL,
    channel_modes jsonb DEFAULT '[]'::jsonb NOT NULL,
    ban_rules jsonb DEFAULT '[]'::jsonb NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE common.chat_channel_user_caches (
    id integer NOT NULL,
    display_name character varying NOT NULL,
    user_name character varying NOT NULL,
    channel_name character varying NOT NULL,
    server_id uuid NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    remote_ip inet NOT NULL,
    remote_port integer NOT NULL,
    key_values jsonb DEFAULT '{}'::jsonb NOT NULL,
    role character varying DEFAULT 'member'::character varying NOT NULL,
    member_modes jsonb DEFAULT '[]'::jsonb NOT NULL,
    CONSTRAINT chat_member_modes_array CHECK ((jsonb_typeof(member_modes) = 'array'::text)),
    CONSTRAINT chat_role_valid CHECK (((role)::text = ANY ((ARRAY['owner'::character varying, 'operator'::character varying, 'half_operator'::character varying, 'member'::character varying])::text[])))
);

CREATE SEQUENCE common.chat_channel_user_caches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE common.chat_channel_user_caches_id_seq OWNED BY common.chat_channel_user_caches.id;

CREATE TABLE common.mls_channels (
    channelid integer NOT NULL,
    app_id bigint NOT NULL,
    name text NOT NULL,
    max_players integer DEFAULT 256 NOT NULL,
    CONSTRAINT mls_channels_max_players_check CHECK ((max_players > 0))
);

CREATE VIEW common.chat_channels AS
 SELECT 'peerchat'::text AS protocol,
    (chat_channel_caches.game_name)::text AS application,
    (chat_channel_caches.channel_name)::text AS channel_id,
    (chat_channel_caches.room_name)::text AS title,
    chat_channel_caches.max_num_user AS capacity
   FROM common.chat_channel_caches
UNION ALL
 SELECT 'mls'::text AS protocol,
    (mls_channels.app_id)::text AS application,
    (mls_channels.channelid)::text AS channel_id,
    mls_channels.name AS title,
    mls_channels.max_players AS capacity
   FROM common.mls_channels
UNION ALL
 SELECT 'arcade'::text AS protocol,
    'chatclub'::text AS application,
    arcade_chatclubs.channel AS channel_id,
    arcade_chatclubs.title,
    NULL::integer AS capacity
   FROM common.arcade_chatclubs;

CREATE UNLOGGED TABLE common.mls_channel_players (
    channel_id integer NOT NULL,
    accountid integer NOT NULL,
    joined_at bigint DEFAULT (EXTRACT(epoch FROM now()))::bigint NOT NULL
);

CREATE VIEW common.chat_members AS
 SELECT 'peerchat'::text AS protocol,
    (c.game_name)::text AS application,
    (c.channel_name)::text AS channel_id,
    (m.display_name)::text AS member_id
   FROM (common.chat_channel_user_caches m
     JOIN common.chat_channel_caches c USING (channel_name))
UNION ALL
 SELECT 'mls'::text AS protocol,
    (c.app_id)::text AS application,
    (c.channelid)::text AS channel_id,
    (p.accountid)::text AS member_id
   FROM (common.mls_channel_players p
     JOIN common.mls_channels c ON ((c.channelid = p.channel_id)));

CREATE TABLE common.chat_user_caches (
    display_name character varying NOT NULL,
    server_id uuid NOT NULL,
    user_name character varying,
    game_name character varying,
    remote_ip inet NOT NULL,
    remote_port integer NOT NULL,
    key_value jsonb DEFAULT '{}'::jsonb NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE common.frontend_info (
    id integer NOT NULL,
    server_id uuid NOT NULL,
    server_name character varying NOT NULL,
    external_ip character varying NOT NULL,
    listening_ip inet NOT NULL,
    listening_port integer NOT NULL,
    update_time timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    protocol character varying(32) DEFAULT 'gamespy'::character varying NOT NULL,
    instance_id uuid,
    CONSTRAINT frontend_protocol_format CHECK (((protocol)::text ~ '^[a-z][a-z0-9_]{0,31}$'::text))
);

CREATE SEQUENCE common.frontend_info_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE common.frontend_info_id_seq OWNED BY common.frontend_info.id;

ALTER TABLE common.mls_channels ALTER COLUMN channelid ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME common.mls_channels_channelid_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE common.partner_issuers (
    issuer character varying(96) NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    resolver_url text,
    CONSTRAINT issuer_format CHECK (((issuer)::text ~ '^[a-z0-9][a-z0-9_.:-]{0,95}$'::text))
);

CREATE TABLE common.partner_keys (
    issuer character varying(96) NOT NULL,
    purpose character varying(8) NOT NULL,
    key_id character varying(96) NOT NULL,
    public_key text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    not_before timestamp with time zone,
    not_after timestamp with time zone,
    CONSTRAINT partner_keys_check CHECK ((not_before < not_after)),
    CONSTRAINT partner_keys_purpose_check CHECK (((purpose)::text = ANY ((ARRAY['request'::character varying, 'response'::character varying])::text[])))
);

CREATE TABLE common.partner_request_nonces (
    nonce_hash text NOT NULL,
    expires_at timestamp with time zone NOT NULL
);

CREATE TABLE common.partner_rules (
    issuer character varying(96) NOT NULL,
    partner_id integer NOT NULL,
    namespace_id integer NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    game_names text[] DEFAULT '{}'::text[] NOT NULL,
    CONSTRAINT partner_rules_check CHECK (((partner_id >= 0) AND (namespace_id >= 0)))
);

CREATE TABLE common.partner_tokens (
    token_hash character varying(64) NOT NULL,
    issuer character varying(96) NOT NULL,
    partner_id integer NOT NULL,
    namespace_id integer NOT NULL,
    attributes jsonb NOT NULL,
    challenge character varying(255) NOT NULL,
    expires_at bigint NOT NULL,
    revoked boolean DEFAULT false NOT NULL
);

CREATE TABLE common.relay_leases (
    owner_id uuid NOT NULL,
    session_id character varying(32) NOT NULL,
    kind character varying NOT NULL,
    ttl_seconds integer NOT NULL,
    capacity integer NOT NULL,
    participants text[] NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT relay_leases_capacity_check CHECK (((capacity >= 1) AND (capacity <= 64))),
    CONSTRAINT relay_leases_check CHECK ((cardinality(participants) <= capacity)),
    CONSTRAINT relay_leases_ttl_seconds_check CHECK (((ttl_seconds >= 1) AND (ttl_seconds <= 86400)))
);

ALTER TABLE ONLY common.chat_channel_user_caches ALTER COLUMN id SET DEFAULT nextval('common.chat_channel_user_caches_id_seq'::regclass);

ALTER TABLE ONLY common.frontend_info ALTER COLUMN id SET DEFAULT nextval('common.frontend_info_id_seq'::regclass);

ALTER TABLE ONLY common.arcade_chatclubs
    ADD CONSTRAINT arcade_chatclubs_channel_key UNIQUE (channel);

ALTER TABLE ONLY common.arcade_chatclubs
    ADD CONSTRAINT arcade_chatclubs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY common.broker_events
    ADD CONSTRAINT broker_events_pkey PRIMARY KEY (id);

ALTER TABLE ONLY common.chat_channel_caches
    ADD CONSTRAINT chat_channel_caches_pkey PRIMARY KEY (channel_name);

ALTER TABLE ONLY common.chat_channel_user_caches
    ADD CONSTRAINT chat_channel_user_caches_pkey PRIMARY KEY (id);

ALTER TABLE ONLY common.chat_user_caches
    ADD CONSTRAINT chat_user_caches_pkey PRIMARY KEY (display_name);

ALTER TABLE ONLY common.frontend_info
    ADD CONSTRAINT frontend_identity UNIQUE (protocol, server_id, server_name);

ALTER TABLE ONLY common.frontend_info
    ADD CONSTRAINT frontend_info_pkey PRIMARY KEY (id);

ALTER TABLE ONLY common.mls_channel_players
    ADD CONSTRAINT mls_channel_players_pkey PRIMARY KEY (accountid);

ALTER TABLE ONLY common.mls_channels
    ADD CONSTRAINT mls_channels_app_id_name_key UNIQUE (app_id, name);

ALTER TABLE ONLY common.mls_channels
    ADD CONSTRAINT mls_channels_pkey PRIMARY KEY (channelid);

ALTER TABLE ONLY common.partner_issuers
    ADD CONSTRAINT partner_issuers_pkey PRIMARY KEY (issuer);

ALTER TABLE ONLY common.partner_keys
    ADD CONSTRAINT partner_keys_pkey PRIMARY KEY (issuer, purpose, key_id);

ALTER TABLE ONLY common.partner_request_nonces
    ADD CONSTRAINT partner_request_nonces_pkey PRIMARY KEY (nonce_hash);

ALTER TABLE ONLY common.partner_rules
    ADD CONSTRAINT partner_rules_pkey PRIMARY KEY (issuer, partner_id, namespace_id);

ALTER TABLE ONLY common.partner_tokens
    ADD CONSTRAINT partner_tokens_pkey PRIMARY KEY (token_hash);

ALTER TABLE ONLY common.relay_leases
    ADD CONSTRAINT relay_leases_pkey PRIMARY KEY (owner_id, session_id);

CREATE INDEX arcade_room_owners ON common.arcade_chatclubs USING btree (profile_id);

CREATE UNIQUE INDEX arcade_room_titles ON common.arcade_chatclubs USING btree (lower(split_part(title, '|'::text, 1)));

CREATE INDEX broker_events_expiry ON common.broker_events USING btree (expires_at);

CREATE INDEX mls_channel_players_idx ON common.mls_channel_players USING btree (channel_id);

CREATE INDEX partner_request_nonces_expiry ON common.partner_request_nonces USING btree (expires_at);

CREATE INDEX partner_token_expiry ON common.partner_tokens USING btree (expires_at);

CREATE INDEX relay_leases_expiry ON common.relay_leases USING btree (expires_at);

ALTER TABLE ONLY common.chat_channel_user_caches
    ADD CONSTRAINT chat_channel_user_caches_channel_name_fkey FOREIGN KEY (channel_name) REFERENCES common.chat_channel_caches(channel_name) ON DELETE CASCADE;

ALTER TABLE ONLY common.chat_channel_user_caches
    ADD CONSTRAINT chat_channel_user_caches_nick_name_fkey FOREIGN KEY (display_name) REFERENCES common.chat_user_caches(display_name) ON DELETE CASCADE;

ALTER TABLE ONLY common.mls_channel_players
    ADD CONSTRAINT mls_channel_players_channel_id_fkey FOREIGN KEY (channel_id) REFERENCES common.mls_channels(channelid) ON DELETE CASCADE;

ALTER TABLE ONLY common.partner_keys
    ADD CONSTRAINT partner_keys_issuer_fkey FOREIGN KEY (issuer) REFERENCES common.partner_issuers(issuer);

ALTER TABLE ONLY common.partner_rules
    ADD CONSTRAINT partner_rules_issuer_fkey FOREIGN KEY (issuer) REFERENCES common.partner_issuers(issuer);

ALTER TABLE ONLY common.partner_tokens
    ADD CONSTRAINT partner_tokens_issuer_partner_id_namespace_id_fkey FOREIGN KEY (issuer, partner_id, namespace_id) REFERENCES common.partner_rules(issuer, partner_id, namespace_id);


CREATE TABLE common.backend_identity (
    mode text PRIMARY KEY, id uuid UNIQUE NOT NULL
);
CREATE TABLE common.frontends (
    id uuid PRIMARY KEY, backend_id uuid NOT NULL REFERENCES common.backend_identity(id),
    shared boolean NOT NULL DEFAULT false, renewal_digest bytea NOT NULL, retry_digest bytea, retry_until timestamptz, disabled boolean DEFAULT false NOT NULL
);
CREATE TABLE common.frontend_instances (
    frontend_id uuid PRIMARY KEY REFERENCES common.frontends(id),
    instance_id uuid NOT NULL, access_digest bytea NOT NULL, expires_at timestamptz NOT NULL
);
CREATE TABLE common.backend_instances (
 id uuid PRIMARY KEY, backend_id uuid NOT NULL REFERENCES common.backend_identity(id),
 last_seen timestamptz NOT NULL
);
CREATE TABLE common.account_links (
 backend_id uuid NOT NULL, domain text NOT NULL, account_key text NOT NULL,
 user_id uuid NOT NULL, PRIMARY KEY(backend_id,domain,account_key)
);
CREATE TABLE common.client_sessions (
 id uuid PRIMARY KEY, backend_id uuid NOT NULL, user_id uuid NOT NULL,
 created_at timestamptz NOT NULL, expires_at timestamptz NOT NULL, revoked_at timestamptz
);
CREATE UNIQUE INDEX live_cluster_user ON common.client_sessions(backend_id,user_id) WHERE revoked_at IS NULL;
CREATE TABLE common.session_bindings (
 owner_id uuid PRIMARY KEY, session_id uuid NOT NULL REFERENCES common.client_sessions ON DELETE CASCADE,
 frontend_id uuid NOT NULL, instance_id uuid NOT NULL, remote_id uuid UNIQUE, token_digest bytea NOT NULL,
 expires_at timestamptz NOT NULL, verified_at timestamptz NOT NULL
);
CREATE TABLE common.client_connections (
 id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES common.session_bindings ON DELETE CASCADE,
 server_id uuid NOT NULL, game text NOT NULL, service text NOT NULL, profile_id bigint, token_digest bytea
);
CREATE INDEX client_binding_owner ON common.session_bindings(session_id);
CREATE INDEX connection_owner ON common.client_connections(owner_id);
CREATE VIEW common.frontend_servers AS SELECT server_id, instance_id, protocol, server_name, update_time FROM common.frontend_info;
ALTER TABLE common.broker_events ADD COLUMN recorded_at timestamptz NOT NULL DEFAULT clock_timestamp();
CREATE INDEX broker_replay ON common.broker_events(topic,recorded_at);
CREATE TABLE common.event_subscriptions (
 owner_id uuid NOT NULL, server_id uuid NOT NULL, topic text NOT NULL, started_at timestamptz NOT NULL,
 node_id uuid NOT NULL, stream_id uuid NOT NULL, updated_at timestamptz NOT NULL,
 PRIMARY KEY(owner_id,server_id,topic)
);
CREATE TABLE common.event_receipts (
 owner_id uuid NOT NULL, server_id uuid NOT NULL, event_id uuid REFERENCES common.broker_events(id) ON DELETE CASCADE,
 PRIMARY KEY(owner_id,server_id,event_id)
);
CREATE TABLE common.session_personas (
 owner_id uuid REFERENCES common.session_bindings ON DELETE CASCADE,
 partner_id int NOT NULL, namespace_id int NOT NULL,
 issuer text NOT NULL, attributes jsonb NOT NULL,
 PRIMARY KEY(owner_id,partner_id,namespace_id)
);

CREATE TABLE common.device_proofs (
 thumbprint text NOT NULL, proof_id uuid NOT NULL,
 expires_at timestamptz NOT NULL, PRIMARY KEY(thumbprint,proof_id)
);
CREATE INDEX device_proof_expiry ON common.device_proofs(expires_at);
CREATE TABLE common.launch_checks (
 token_id uuid PRIMARY KEY, backend_id uuid NOT NULL,
 public_origin text NOT NULL, expires_at timestamptz NOT NULL
);
CREATE INDEX launch_check_expiry ON common.launch_checks(expires_at);

CREATE TABLE common.player_handoffs (
    transport uuid NOT NULL, verifier bytea NOT NULL,
    owner_id uuid NOT NULL REFERENCES common.session_bindings ON DELETE CASCADE,
    expires_at timestamptz NOT NULL, PRIMARY KEY(transport,verifier)
);
CREATE INDEX handoff_expiry ON common.player_handoffs(expires_at);
