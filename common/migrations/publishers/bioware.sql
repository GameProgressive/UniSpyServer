-- NWN1 and NWN2 share one account and buddy namespace.
CREATE TABLE bioware.biomaster_accounts (
    name text PRIMARY KEY CHECK (octet_length(name) BETWEEN 1 AND 256),
    password_md5_hex text NOT NULL CHECK (password_md5_hex ~ '^[a-f0-9]{32}$'),
    email text CHECK (octet_length(email) <= 1024)
);
CREATE TABLE bioware.biomaster_buddies (
    account text NOT NULL CHECK (octet_length(account) BETWEEN 1 AND 256),
    buddy text NOT NULL CHECK (octet_length(buddy) BETWEEN 1 AND 256),
    PRIMARY KEY (account, buddy)
);
CREATE TABLE bioware.biomaster_cdkeys (
    publickey text PRIMARY KEY CHECK (octet_length(publickey) BETWEEN 1 AND 256),
    expansion smallint NOT NULL CHECK (expansion BETWEEN 0 AND 3),
    first_account text NOT NULL,
    status text NOT NULL DEFAULT 'valid' CHECK (status IN ('valid','banned')),
    first_seen timestamptz NOT NULL DEFAULT now(),
    last_seen timestamptz NOT NULL DEFAULT now()
);

-- Expiring registry entries are shared by all gateway workers.
CREATE TABLE bioware.biomaster_servers (
    ip inet NOT NULL,
    port integer NOT NULL CHECK (port BETWEEN 1 AND 65535),
    lport integer NOT NULL CHECK (lport BETWEEN 0 AND 65535),
    platform smallint NOT NULL DEFAULT 0,
    gametype smallint NOT NULL DEFAULT 0,
    build integer NOT NULL DEFAULT 0,
    gamespy smallint NOT NULL DEFAULT 0,
    expansion smallint NOT NULL DEFAULT 0,
    modulename text,
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (ip, port)
);
CREATE INDEX biomaster_servers_expiry ON bioware.biomaster_servers(expires_at);

CREATE TABLE bioware.biomaster_presence (
    account text PRIMARY KEY,
    ip inet NOT NULL,
    port integer NOT NULL CHECK (port BETWEEN 1 AND 65535),
    game_port integer NOT NULL CHECK (game_port BETWEEN 0 AND 65535),
    public_keys text[] NOT NULL,
    -- Registered players follow their server's expiry instead.
    expires_at timestamptz
);
CREATE INDEX biomaster_presence_server ON bioware.biomaster_presence(ip, port);
CREATE INDEX biomaster_presence_expiry ON bioware.biomaster_presence(expires_at)
    WHERE expires_at IS NOT NULL;

CREATE TABLE bioware.biomaster_availability (
    account text PRIMARY KEY,
    availability integer NOT NULL CHECK (availability BETWEEN 0 AND 65535),
    expires_at timestamptz NOT NULL
);
CREATE INDEX biomaster_availability_expiry ON bioware.biomaster_availability(expires_at);
