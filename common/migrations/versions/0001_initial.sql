-- PostgreSQL bootstrap for a new database. Existing P0 installs use migrations/schema_p1.sql.
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
CREATE SCHEMA unispy AUTHORIZATION unispy;
SET search_path TO unispy;

CREATE TABLE atlas_sessions (
    id UUID NOT NULL,
    game_id INTEGER NOT NULL,
    host_id INTEGER NOT NULL,
    host_connection UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE atlas_sessions OWNER TO unispy;

CREATE TABLE chat_channel_caches (
    channel_name VARCHAR NOT NULL,
    server_id UUID NOT NULL,
    creator VARCHAR,
    game_name VARCHAR NOT NULL,
    room_name VARCHAR NOT NULL,
    topic VARCHAR,
    password VARCHAR,
    group_id INTEGER NOT NULL,
    max_num_user INTEGER NOT NULL,
    key_values JSONB DEFAULT '{}'::jsonb NOT NULL,
    invited_nicks JSONB DEFAULT '[]'::jsonb NOT NULL,
    modes JSONB DEFAULT '[]'::jsonb NOT NULL,
    banned_nicks JSONB DEFAULT '[]'::jsonb NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (channel_name)
);
ALTER TABLE chat_channel_caches OWNER TO unispy;

CREATE TABLE chat_user_caches (
    nick_name VARCHAR NOT NULL,
    server_id UUID NOT NULL,
    user_name VARCHAR,
    game_name VARCHAR,
    remote_ip INET NOT NULL,
    remote_port INTEGER NOT NULL,
    key_value JSONB DEFAULT '{}'::jsonb NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (nick_name)
);
ALTER TABLE chat_user_caches OWNER TO unispy;

CREATE TABLE frontend_info (
    id SERIAL NOT NULL,
    server_id UUID NOT NULL,
    server_name VARCHAR NOT NULL,
    external_ip VARCHAR NOT NULL,
    listening_ip INET NOT NULL,
    listening_port INTEGER NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE frontend_info OWNER TO unispy;

CREATE TABLE game_server_caches (
    id SERIAL NOT NULL,
    instant_key VARCHAR(10),
    server_id UUID NOT NULL,
    host_ip_address INET NOT NULL,
    game_name VARCHAR NOT NULL,
    query_report_port INTEGER NOT NULL,
    status SMALLINT NOT NULL,
    data JSONB DEFAULT '{}'::jsonb NOT NULL,
    available BOOLEAN,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE game_server_caches OWNER TO unispy;

CREATE TABLE game_status_snapshot (
    id SERIAL NOT NULL,
    connection_id INTEGER NOT NULL,
    session_key TEXT NOT NULL,
    game_name TEXT NOT NULL,
    game_data JSONB NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE game_status_snapshot OWNER TO unispy;
CREATE UNIQUE INDEX snapshot_stream_game ON game_status_snapshot ((game_data ->> 'stream'), game_name, session_key, connection_id);

CREATE TABLE games (
    game_id INTEGER NOT NULL,
    game_name VARCHAR NOT NULL,
    secret_key VARCHAR,
    description VARCHAR(4095) NOT NULL,
    disabled BOOLEAN DEFAULT false NOT NULL,
    PRIMARY KEY (game_id)
);
ALTER TABLE games OWNER TO unispy;

CREATE TABLE init_packet_caches (
    id SERIAL NOT NULL,
    cookie BIGINT NOT NULL,
    server_id UUID NOT NULL,
    version INTEGER NOT NULL,
    port_type SMALLINT NOT NULL,
    client_index SMALLINT NOT NULL,
    game_name VARCHAR,
    use_game_port BOOLEAN NOT NULL,
    public_ip VARCHAR NOT NULL,
    public_port INTEGER NOT NULL,
    private_ip VARCHAR NOT NULL,
    private_port INTEGER NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE init_packet_caches OWNER TO unispy;

CREATE TABLE messages (
    id SERIAL NOT NULL,
    namespace_id INTEGER NOT NULL,
    type INTEGER,
    from_user_id INTEGER NOT NULL,
    to_user_id INTEGER NOT NULL,
    date TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    message TEXT NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE messages OWNER TO unispy;

CREATE TABLE nat_result_caches (
    id SERIAL NOT NULL,
    cookie BIGINT NOT NULL,
    public_ip INET NOT NULL,
    private_ip INET NOT NULL,
    is_success BOOLEAN NOT NULL,
    port_mapping_scheme SMALLINT NOT NULL,
    nat_type SMALLINT NOT NULL,
    port_type SMALLINT NOT NULL,
    client_index SMALLINT NOT NULL,
    game_name VARCHAR NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE nat_result_caches OWNER TO unispy;

CREATE TABLE partner (
    partner_id SERIAL NOT NULL,
    partner_name VARCHAR NOT NULL,
    PRIMARY KEY (partner_id)
);
ALTER TABLE partner OWNER TO unispy;

CREATE TABLE relay_server_caches (
    id SERIAL NOT NULL,
    server_id UUID NOT NULL,
    public_ip VARCHAR NOT NULL,
    public_port INTEGER NOT NULL,
    client_count INTEGER NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE relay_server_caches OWNER TO unispy;

CREATE TABLE sakestorage (
    game_id INTEGER,
    owner_id INTEGER,
    lock_digest TEXT,
    lock_until TIMESTAMP WITH TIME ZONE,
    id SERIAL NOT NULL,
    table_id VARCHAR NOT NULL,
    record JSONB NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE sakestorage OWNER TO unispy;
CREATE INDEX sake_owner ON sakestorage (game_id, table_id, owner_id);

CREATE TABLE users (
    id SERIAL NOT NULL,
    email VARCHAR NOT NULL,
    password VARCHAR NOT NULL,
    email_verified BOOLEAN DEFAULT true NOT NULL,
    last_ip INET,
    last_online TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_date TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    banned BOOLEAN DEFAULT false NOT NULL,
    deleted BOOLEAN DEFAULT false NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (email)
);
ALTER TABLE users OWNER TO unispy;

CREATE TABLE web_sessions (
    digest TEXT NOT NULL,
    game_id INTEGER NOT NULL,
    profile_id INTEGER NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE DEFAULT now() + interval '1 day' NOT NULL,
    PRIMARY KEY (digest)
);
ALTER TABLE web_sessions OWNER TO unispy;
CREATE INDEX web_session_expiry ON web_sessions (expires_at);

CREATE TABLE atlas_connections (
    id UUID NOT NULL,
    session_id UUID NOT NULL,
    profile_id INTEGER NOT NULL,
    snapshot BYTEA,
    submitted_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    UNIQUE (session_id, profile_id),
    FOREIGN KEY(session_id) REFERENCES atlas_sessions (id)
);
ALTER TABLE atlas_connections OWNER TO unispy;

CREATE TABLE chat_channel_user_caches (
    id SERIAL NOT NULL,
    nick_name VARCHAR NOT NULL,
    user_name VARCHAR NOT NULL,
    channel_name VARCHAR NOT NULL,
    server_id UUID NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    is_voiceable BOOLEAN NOT NULL,
    is_channel_operator BOOLEAN NOT NULL,
    is_channel_creator BOOLEAN NOT NULL,
    remote_ip INET NOT NULL,
    remote_port INTEGER NOT NULL,
    key_values JSONB DEFAULT '{}'::jsonb NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(nick_name) REFERENCES chat_user_caches (nick_name) ON DELETE CASCADE,
    FOREIGN KEY(channel_name) REFERENCES chat_channel_caches (channel_name) ON DELETE CASCADE
);
ALTER TABLE chat_channel_user_caches OWNER TO unispy;

CREATE TABLE grouplist (
    group_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    room_name TEXT NOT NULL,
    PRIMARY KEY (group_id),
    FOREIGN KEY(game_id) REFERENCES games (game_id)
);
ALTER TABLE grouplist OWNER TO unispy;

CREATE TABLE profiles (
    id SERIAL NOT NULL,
    user_id INTEGER NOT NULL,
    nick VARCHAR NOT NULL,
    server_flag INTEGER DEFAULT 0 NOT NULL,
    status SMALLINT DEFAULT 0 NOT NULL,
    status_string VARCHAR DEFAULT 'I love UniSpy' NOT NULL,
    extra_info JSONB DEFAULT '{}'::jsonb NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(user_id) REFERENCES users (id),
    UNIQUE (nick)
);
ALTER TABLE profiles OWNER TO unispy;

CREATE TABLE black_list (
    id SERIAL NOT NULL,
    profile_id INTEGER NOT NULL,
    target_id INTEGER NOT NULL,
    namespace_id INTEGER NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(profile_id) REFERENCES profiles (id)
);
ALTER TABLE black_list OWNER TO unispy;

CREATE TABLE friend_list (
    id SERIAL NOT NULL,
    profile_id INTEGER NOT NULL,
    target_id INTEGER NOT NULL,
    namespace_id INTEGER NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(profile_id) REFERENCES profiles (id),
    FOREIGN KEY(target_id) REFERENCES profiles (id)
);
ALTER TABLE friend_list OWNER TO unispy;

CREATE TABLE friend_request (
    id SERIAL NOT NULL,
    sender_profile_id INTEGER NOT NULL,
    receiver_profile_id INTEGER NOT NULL,
    namespace_id INTEGER NOT NULL,
    reason VARCHAR NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(sender_profile_id) REFERENCES profiles (id),
    FOREIGN KEY(receiver_profile_id) REFERENCES profiles (id)
);
ALTER TABLE friend_request OWNER TO unispy;

CREATE TABLE pstorage (
    id SERIAL NOT NULL,
    profile_id INTEGER NOT NULL,
    persist_type INTEGER NOT NULL,
    data_index INTEGER NOT NULL,
    data VARCHAR NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(profile_id) REFERENCES profiles (id)
);
ALTER TABLE pstorage OWNER TO unispy;

CREATE TABLE subprofiles (
    id SERIAL NOT NULL,
    profile_id INTEGER NOT NULL,
    unique_nick VARCHAR,
    namespace_id INTEGER DEFAULT 0 NOT NULL,
    partner_id INTEGER DEFAULT 0 NOT NULL,
    product_id INTEGER,
    game_name TEXT,
    cd_key_enc VARCHAR,
    firewall SMALLINT DEFAULT 0 NOT NULL,
    port INTEGER DEFAULT 0 NOT NULL,
    auth_token VARCHAR,
    session_key VARCHAR,
    PRIMARY KEY (id),
    FOREIGN KEY(profile_id) REFERENCES profiles (id)
);
ALTER TABLE subprofiles OWNER TO unispy;

RESET search_path;
