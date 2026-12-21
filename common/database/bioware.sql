CREATE SCHEMA bioware;

CREATE TABLE bioware.biomaster_accounts (
    name text NOT NULL,
    password_md5_hex text NOT NULL,
    email text,
    CONSTRAINT biomaster_accounts_email_check CHECK ((octet_length(email) <= 1024)),
    CONSTRAINT biomaster_accounts_name_check CHECK (((octet_length(name) >= 1) AND (octet_length(name) <= 256))),
    CONSTRAINT biomaster_accounts_password_md5_hex_check CHECK ((password_md5_hex ~ '^[a-f0-9]{32}$'::text))
);

CREATE TABLE bioware.biomaster_availability (
    account text NOT NULL,
    availability integer NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT biomaster_availability_availability_check CHECK (((availability >= 0) AND (availability <= 65535)))
);

CREATE TABLE bioware.biomaster_buddies (
    account text NOT NULL,
    buddy text NOT NULL,
    CONSTRAINT biomaster_buddies_account_check CHECK (((octet_length(account) >= 1) AND (octet_length(account) <= 256))),
    CONSTRAINT biomaster_buddies_buddy_check CHECK (((octet_length(buddy) >= 1) AND (octet_length(buddy) <= 256)))
);

CREATE TABLE bioware.biomaster_cdkeys (
    publickey text NOT NULL,
    expansion smallint NOT NULL,
    first_account text NOT NULL,
    status text DEFAULT 'valid'::text NOT NULL,
    first_seen timestamp with time zone DEFAULT now() NOT NULL,
    last_seen timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT biomaster_cdkeys_expansion_check CHECK (((expansion >= 0) AND (expansion <= 3))),
    CONSTRAINT biomaster_cdkeys_publickey_check CHECK (((octet_length(publickey) >= 1) AND (octet_length(publickey) <= 256))),
    CONSTRAINT biomaster_cdkeys_status_check CHECK ((status = ANY (ARRAY['valid'::text, 'banned'::text])))
);

CREATE TABLE bioware.biomaster_presence (
    account text NOT NULL,
    ip inet NOT NULL,
    port integer NOT NULL,
    game_port integer NOT NULL,
    public_keys text[] NOT NULL,
    expires_at timestamp with time zone,
    CONSTRAINT biomaster_presence_game_port_check CHECK (((game_port >= 0) AND (game_port <= 65535))),
    CONSTRAINT biomaster_presence_port_check CHECK (((port >= 1) AND (port <= 65535)))
);

CREATE TABLE bioware.biomaster_servers (
    ip inet NOT NULL,
    port integer NOT NULL,
    lport integer NOT NULL,
    platform smallint DEFAULT 0 NOT NULL,
    gametype smallint DEFAULT 0 NOT NULL,
    build integer DEFAULT 0 NOT NULL,
    gamespy smallint DEFAULT 0 NOT NULL,
    expansion smallint DEFAULT 0 NOT NULL,
    modulename text,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT biomaster_servers_lport_check CHECK (((lport >= 0) AND (lport <= 65535))),
    CONSTRAINT biomaster_servers_port_check CHECK (((port >= 1) AND (port <= 65535)))
);

ALTER TABLE ONLY bioware.biomaster_accounts
    ADD CONSTRAINT biomaster_accounts_pkey PRIMARY KEY (name);

ALTER TABLE ONLY bioware.biomaster_availability
    ADD CONSTRAINT biomaster_availability_pkey PRIMARY KEY (account);

ALTER TABLE ONLY bioware.biomaster_buddies
    ADD CONSTRAINT biomaster_buddies_pkey PRIMARY KEY (account, buddy);

ALTER TABLE ONLY bioware.biomaster_cdkeys
    ADD CONSTRAINT biomaster_cdkeys_pkey PRIMARY KEY (publickey);

ALTER TABLE ONLY bioware.biomaster_presence
    ADD CONSTRAINT biomaster_presence_pkey PRIMARY KEY (account);

ALTER TABLE ONLY bioware.biomaster_servers
    ADD CONSTRAINT biomaster_servers_pkey PRIMARY KEY (ip, port);

CREATE INDEX biomaster_availability_expiry ON bioware.biomaster_availability USING btree (expires_at);

CREATE INDEX biomaster_presence_expiry ON bioware.biomaster_presence USING btree (expires_at) WHERE (expires_at IS NOT NULL);

CREATE INDEX biomaster_presence_server ON bioware.biomaster_presence USING btree (ip, port);

CREATE INDEX biomaster_servers_expiry ON bioware.biomaster_servers USING btree (expires_at);
