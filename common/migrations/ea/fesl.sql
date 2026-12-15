-- FESL accounts are publisher identities. GameSpy mappings belong to the
-- existing partner registry and are created after a valid proof.
CREATE TABLE ea.fesl_accounts (
    user_id bigint PRIMARY KEY CHECK (user_id BETWEEN 0 AND 4294967295),
    account_profile_id bigint NOT NULL CHECK (account_profile_id BETWEEN 0 AND 4294967295),
    login text NOT NULL CHECK (login <> ''),
    email text NOT NULL CHECK (email <> ''),
    password_verifier text NOT NULL,
    display_name text NOT NULL,
    country text NOT NULL DEFAULT 'US',
    country_description text NOT NULL DEFAULT '',
    parental_email text NOT NULL DEFAULT '',
    third_party_mail_flag smallint NOT NULL DEFAULT 0,
    dob_day smallint,
    dob_month smallint,
    dob_year integer,
    zip_code text NOT NULL DEFAULT '',
    gender text NOT NULL DEFAULT '',
    ea_mail_flag smallint NOT NULL DEFAULT 0,
    enabled boolean NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX fesl_login ON ea.fesl_accounts(lower(login));
CREATE UNIQUE INDEX fesl_email ON ea.fesl_accounts(lower(email));

CREATE TABLE ea.fesl_personas (
    profile_id bigint PRIMARY KEY CHECK (profile_id BETWEEN 0 AND 4294967295),
    user_id bigint NOT NULL REFERENCES ea.fesl_accounts ON DELETE CASCADE,
    name text NOT NULL CHECK (name <> ''),
    UNIQUE (user_id, profile_id)
);
CREATE UNIQUE INDEX fesl_persona_name ON ea.fesl_personas(lower(name));

CREATE TABLE ea.fesl_game_features (
    user_id bigint NOT NULL REFERENCES ea.fesl_accounts ON DELETE CASCADE,
    game_feature_id text NOT NULL,
    status integer NOT NULL,
    entitlement_expiration_days integer NOT NULL,
    entitlement_expiration_date text NOT NULL DEFAULT '',
    message text NOT NULL DEFAULT '',
    PRIMARY KEY (user_id, game_feature_id)
);

CREATE TABLE ea.fesl_entitlements (
    user_id bigint NOT NULL REFERENCES ea.fesl_accounts ON DELETE CASCADE,
    entitlement_id text NOT NULL,
    entitlement_tag text NOT NULL,
    status text NOT NULL,
    group_name text NOT NULL,
    product_catalog text NOT NULL,
    product_id text NOT NULL,
    expires boolean NOT NULL DEFAULT false,
    grant_start_date text NOT NULL DEFAULT '',
    grant_end_date text NOT NULL DEFAULT '',
    attributes jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(attributes) = 'array'),
    PRIMARY KEY (user_id, entitlement_id)
);

CREATE TABLE ea.fesl_title_data (
    domain text PRIMARY KEY CHECK (octet_length(domain) BETWEEN 1 AND 128),
    min_ping_sites_to_ping integer NOT NULL DEFAULT 0,
    ping_sites jsonb NOT NULL DEFAULT '[]' CHECK (
        jsonb_typeof(ping_sites) = 'array' AND min_ping_sites_to_ping BETWEEN 0 AND jsonb_array_length(ping_sites)
    ),
    telemetry_token text NOT NULL DEFAULT '',
    telemetry_enabled text NOT NULL DEFAULT '',
    telemetry_disabled text NOT NULL DEFAULT '',
    telemetry_filters text NOT NULL DEFAULT ''
);

CREATE TABLE ea.fesl_sessions (
    connection_id text PRIMARY KEY,
    sequence bigint NOT NULL DEFAULT 0 CHECK (sequence BETWEEN 0 AND 4294967295),
    user_id bigint REFERENCES ea.fesl_accounts ON DELETE CASCADE,
    profile_id bigint,
    lkey text,
    expires_at timestamptz NOT NULL,
    FOREIGN KEY(user_id, profile_id) REFERENCES ea.fesl_personas(user_id, profile_id) ON DELETE CASCADE,
    CHECK ((user_id IS NULL) = (lkey IS NULL))
);
CREATE INDEX fesl_session_expiry ON ea.fesl_sessions(expires_at);

-- Index only the grants created by FESL. The shared registry is authoritative.
CREATE TABLE ea.fesl_grants (
    token_hash varchar(64) PRIMARY KEY REFERENCES common.partner_tokens(token_hash) ON DELETE CASCADE,
    user_id bigint NOT NULL REFERENCES ea.fesl_accounts ON DELETE CASCADE,
    profile_id bigint NOT NULL,
    expires_at bigint NOT NULL
);
CREATE INDEX fesl_grant_expiry ON ea.fesl_grants(expires_at);
CREATE INDEX fesl_grant_profile ON ea.fesl_grants(user_id, profile_id);
