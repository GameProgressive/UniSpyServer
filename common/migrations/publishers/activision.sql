CREATE TABLE activision.th_publication_settings (
    singleton BOOLEAN PRIMARY KEY DEFAULT true CHECK (singleton),
    upload_quota_bytes BIGINT NOT NULL DEFAULT 67108864 CHECK (upload_quota_bytes > 0),
    upload_quota_files BIGINT NOT NULL DEFAULT 10000 CHECK (upload_quota_files > 0),
    uploads_per_minute BIGINT NOT NULL DEFAULT 6 CHECK (uploads_per_minute BETWEEN 1 AND 4294967295)
);

CREATE TABLE activision.th_vaults (
    root TEXT PRIMARY KEY CHECK (root ~ '^[a-zA-Z0-9_-]{1,23}$'),
    filetype TEXT NOT NULL UNIQUE CHECK (filetype IN ('cap', 'cas', 'cag', 'cat'))
);

CREATE TABLE activision.th_assets (
    thug2_plain BOOLEAN NOT NULL DEFAULT FALSE,
    host TEXT NOT NULL CHECK (host IN ('www.thugonline.com', 'www.thug2online.com')),
    path TEXT NOT NULL CHECK (path LIKE '/%' AND octet_length(path) <= 256
        AND path <> '/cgi-bin/upload2.pl'),
    body BYTEA NOT NULL CHECK (octet_length(body) <= CASE
        WHEN path LIKE '/faces/%' THEN 32768 ELSE 99999 END),
    PRIMARY KEY (host, path)
);

-- Keep existing uploads across vault reconfiguration.
CREATE TABLE activision.th_uploads (
    root TEXT NOT NULL CHECK (root ~ '^[a-zA-Z0-9_-]{1,23}$'),
    filename TEXT NOT NULL CHECK (filename ~ '^[0-9a-f]{16}[.](cap|cas|cag|cat)$'),
    upload JSONB NOT NULL CHECK (jsonb_typeof(upload) = 'object'),
    body BYTEA NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 81920),
    published BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (root, filename)
);

CREATE INDEX th_uploads_listing ON activision.th_uploads(root, published, created_at DESC, filename);

CREATE TABLE activision.th_upload_rate (
    client_ip INET PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    attempts BIGINT NOT NULL DEFAULT 1
);
CREATE INDEX th_upload_rate_expiry ON activision.th_upload_rate(started_at);

-- An empty allowlist keeps unreviewed binary files off public endpoints.
CREATE TABLE activision.th_reviewers (
    client_ip INET PRIMARY KEY
);

INSERT INTO activision.th_publication_settings DEFAULT VALUES;
INSERT INTO activision.th_vaults (root, filetype) VALUES
    ('levels','cap'), ('skaters','cas'), ('goals','cag'), ('tricks','cat');

-- Both formats contain the synthetic message 'Welcome to UniSpy.' only.
INSERT INTO activision.th_assets (host, path, body) VALUES
    ('www.thugonline.com','/motd.txt','2039516426 0 Welcome to UniSpy.'),
    ('www.thug2online.com','/motd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex')),
    ('www.thug2online.com','/testmotd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex')),
    ('www.thugonline.com','/levels/dir_list.txt',E'Community\r\n'),
    ('www.thugonline.com','/skaters/dir_list.txt',E'Community\r\n'),
    ('www.thugonline.com','/goals/dir_list.txt',E'Community\r\n'),
    ('www.thugonline.com','/tricks/dir_list.txt',E'Community\r\n');
