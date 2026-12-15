-- NAS accounts are random 43-bit identifiers, distinct from GameSpy account IDs.
CREATE TABLE dwc.nas_accounts (
    userid BIGINT PRIMARY KEY CHECK (userid > 0 AND userid < 8796093022208),
    password_salt BYTEA,
    password_hash BYTEA,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((password_salt IS NULL) = (password_hash IS NULL)),
    CHECK (octet_length(password_salt) = 16 AND octet_length(password_hash) = 32)
);

CREATE TABLE dwc.nas_profiles (
    userid BIGINT NOT NULL REFERENCES dwc.nas_accounts(userid) ON DELETE CASCADE,
    gsbrcd VARCHAR(11) NOT NULL CHECK (gsbrcd ~ '^[A-Za-z0-9]{11}$'),
    macadr TEXT,
    apinfo TEXT,
    csnum TEXT,
    cfc TEXT,
    bssid TEXT,
    birth TEXT,
    region TEXT,
    sdkver TEXT,
    makercd TEXT,
    unitcd TEXT,
    lang TEXT,
    devtime TEXT,
    devname TEXT,
    ingamesn TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (userid, gsbrcd)
);

-- Service location tokens have no partner challenge and never grant GameSpy access.
CREATE TABLE dwc.nas_logins (
    token_hash VARCHAR(64) PRIMARY KEY CHECK (token_hash ~ '^[a-f0-9]{64}$'),
    userid BIGINT NOT NULL REFERENCES dwc.nas_accounts(userid) ON DELETE CASCADE,
    profileid BIGINT NOT NULL CHECK (profileid BETWEEN 0 AND 4294967295),
    gamecd VARCHAR(4) NOT NULL CHECK (gamecd ~ '^[A-Za-z0-9]{4}$'),
    gsbrcd VARCHAR(11),
    ip_address INET,
    devtime TEXT,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (userid, gsbrcd) REFERENCES dwc.nas_profiles(userid, gsbrcd) ON DELETE CASCADE
);

CREATE INDEX nas_logins_expiry ON dwc.nas_logins (issued_at);
CREATE INDEX nas_logins_identity ON dwc.nas_logins (userid, gsbrcd, gamecd);
