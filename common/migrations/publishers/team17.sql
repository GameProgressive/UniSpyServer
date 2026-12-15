CREATE TABLE team17.titles (
    title_key TEXT PRIMARY KEY CHECK (octet_length(title_key) BETWEEN 1 AND 255),
    display_name TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE team17.content_resources (
    resource_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title_key TEXT NOT NULL REFERENCES team17.titles(title_key),
    host TEXT NOT NULL CHECK (octet_length(host) BETWEEN 1 AND 255 AND host=lower(host)),
    path TEXT NOT NULL CHECK (path LIKE '/%' AND octet_length(path) <= 2048),
    content_type TEXT NOT NULL DEFAULT 'text/plain; charset=windows-1252'
        CHECK (content_type ~ '^[ -~]+$'),
    body BYTEA NOT NULL CHECK (octet_length(body) <= 16777216),
    cache_control TEXT NOT NULL DEFAULT 'no-cache' CHECK (cache_control ~ '^[ -~]+$'),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (host, path)
);

CREATE INDEX team17_content_title_idx ON team17.content_resources(title_key);

-- Locally authored smoke messages. Operators can replace or disable either title.
INSERT INTO team17.titles (title_key, display_name) VALUES
    ('worms3', 'Worms 3D'), ('wormsforts', 'Worms Forts: Under Siege');
INSERT INTO team17.content_resources (title_key, host, path, body) VALUES
    ('worms3','www.team17.com','/gamespy/web/motd/1073/english',E'Welcome to UniSpy.\r\n'),
    ('wormsforts','www.team17.com','/gamespy/wormsforts/motd/70/english',E'Welcome to UniSpy.\r\n');
