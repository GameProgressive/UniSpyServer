CREATE SCHEMA team17;

CREATE TABLE team17.content_resources (
    resource_id bigint NOT NULL,
    title_key text NOT NULL,
    host text NOT NULL,
    path text NOT NULL,
    content_type text DEFAULT 'text/plain; charset=windows-1252'::text NOT NULL,
    body bytea NOT NULL,
    cache_control text DEFAULT 'no-cache'::text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT content_resources_body_check CHECK ((octet_length(body) <= 16777216)),
    CONSTRAINT content_resources_cache_control_check CHECK ((cache_control ~ '^[ -~]+$'::text)),
    CONSTRAINT content_resources_content_type_check CHECK ((content_type ~ '^[ -~]+$'::text)),
    CONSTRAINT content_resources_host_check CHECK ((((octet_length(host) >= 1) AND (octet_length(host) <= 255)) AND (host = lower(host)))),
    CONSTRAINT content_resources_path_check CHECK (((path ~~ '/%'::text) AND (octet_length(path) <= 2048)))
);

ALTER TABLE team17.content_resources ALTER COLUMN resource_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME team17.content_resources_resource_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE team17.titles (
    title_key text NOT NULL,
    display_name text NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT titles_title_key_check CHECK (((octet_length(title_key) >= 1) AND (octet_length(title_key) <= 255)))
);

ALTER TABLE ONLY team17.content_resources
    ADD CONSTRAINT content_resources_host_path_key UNIQUE (host, path);

ALTER TABLE ONLY team17.content_resources
    ADD CONSTRAINT content_resources_pkey PRIMARY KEY (resource_id);

ALTER TABLE ONLY team17.titles
    ADD CONSTRAINT titles_pkey PRIMARY KEY (title_key);

CREATE INDEX team17_content_title_idx ON team17.content_resources USING btree (title_key);

ALTER TABLE ONLY team17.content_resources
    ADD CONSTRAINT content_resources_title_key_fkey FOREIGN KEY (title_key) REFERENCES team17.titles(title_key);

-- Service defaults
INSERT INTO team17.titles (title_key, display_name) VALUES
    ('worms3', 'Worms 3D'), ('wormsforts', 'Worms Forts: Under Siege');
INSERT INTO team17.content_resources (title_key, host, path, body) VALUES
    ('worms3','www.team17.com','/gamespy/web/motd/1073/english',E'Welcome to UniSpy.\r\n'),
    ('wormsforts','www.team17.com','/gamespy/wormsforts/motd/70/english',E'Welcome to UniSpy.\r\n');
