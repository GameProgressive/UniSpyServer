CREATE SCHEMA activision;

CREATE TABLE activision.th_assets (
    thug2_plain boolean DEFAULT false NOT NULL,
    host text NOT NULL,
    path text NOT NULL,
    body bytea NOT NULL,
    CONSTRAINT th_assets_check CHECK ((octet_length(body) <=
CASE
    WHEN (path ~~ '/faces/%'::text) THEN 32768
    ELSE 99999
END)),
    CONSTRAINT th_assets_host_check CHECK ((host = ANY (ARRAY['www.thugonline.com'::text, 'www.thug2online.com'::text]))),
    CONSTRAINT th_assets_path_check CHECK (((path ~~ '/%'::text) AND (octet_length(path) <= 256) AND (path <> '/cgi-bin/upload2.pl'::text)))
);

CREATE TABLE activision.th_publication_settings (
    singleton boolean DEFAULT true NOT NULL,
    upload_quota_bytes bigint DEFAULT 67108864 NOT NULL,
    upload_quota_files bigint DEFAULT 10000 NOT NULL,
    uploads_per_minute bigint DEFAULT 6 NOT NULL,
    CONSTRAINT th_publication_settings_singleton_check CHECK (singleton),
    CONSTRAINT th_publication_settings_upload_quota_bytes_check CHECK ((upload_quota_bytes > 0)),
    CONSTRAINT th_publication_settings_upload_quota_files_check CHECK ((upload_quota_files > 0)),
    CONSTRAINT th_publication_settings_uploads_per_minute_check CHECK (((uploads_per_minute >= 1) AND (uploads_per_minute <= '4294967295'::bigint)))
);

CREATE TABLE activision.th_reviewers (
    client_ip inet NOT NULL
);

CREATE TABLE activision.th_upload_rate (
    client_ip inet NOT NULL,
    started_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    attempts bigint DEFAULT 1 NOT NULL
);

CREATE TABLE activision.th_uploads (
    root text NOT NULL,
    filename text NOT NULL,
    upload jsonb NOT NULL,
    body bytea NOT NULL,
    published boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT th_uploads_body_check CHECK (((octet_length(body) >= 1) AND (octet_length(body) <= 81920))),
    CONSTRAINT th_uploads_filename_check CHECK ((filename ~ '^[0-9a-f]{16}[.](cap|cas|cag|cat)$'::text)),
    CONSTRAINT th_uploads_root_check CHECK ((root ~ '^[a-zA-Z0-9_-]{1,23}$'::text)),
    CONSTRAINT th_uploads_upload_check CHECK ((jsonb_typeof(upload) = 'object'::text))
);

CREATE TABLE activision.th_vaults (
    root text NOT NULL,
    filetype text NOT NULL,
    CONSTRAINT th_vaults_filetype_check CHECK ((filetype = ANY (ARRAY['cap'::text, 'cas'::text, 'cag'::text, 'cat'::text]))),
    CONSTRAINT th_vaults_root_check CHECK ((root ~ '^[a-zA-Z0-9_-]{1,23}$'::text))
);

ALTER TABLE ONLY activision.th_assets
    ADD CONSTRAINT th_assets_pkey PRIMARY KEY (host, path);

ALTER TABLE ONLY activision.th_publication_settings
    ADD CONSTRAINT th_publication_settings_pkey PRIMARY KEY (singleton);

ALTER TABLE ONLY activision.th_reviewers
    ADD CONSTRAINT th_reviewers_pkey PRIMARY KEY (client_ip);

ALTER TABLE ONLY activision.th_upload_rate
    ADD CONSTRAINT th_upload_rate_pkey PRIMARY KEY (client_ip);

ALTER TABLE ONLY activision.th_uploads
    ADD CONSTRAINT th_uploads_pkey PRIMARY KEY (root, filename);

ALTER TABLE ONLY activision.th_vaults
    ADD CONSTRAINT th_vaults_filetype_key UNIQUE (filetype);

ALTER TABLE ONLY activision.th_vaults
    ADD CONSTRAINT th_vaults_pkey PRIMARY KEY (root);

CREATE INDEX th_upload_rate_expiry ON activision.th_upload_rate USING btree (started_at);

CREATE INDEX th_uploads_listing ON activision.th_uploads USING btree (root, published, created_at DESC, filename);

-- Service defaults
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
