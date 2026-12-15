-- Public assets use paths relative to the C&C content root. No game files are seeded.
CREATE TABLE ea.cnc_content (
    path TEXT PRIMARY KEY CHECK (octet_length(path) BETWEEN 1 AND 2048),
    body BYTEA NOT NULL CHECK (octet_length(body) <= 1048576),
    last_modified TEXT NOT NULL CHECK (
        octet_length(last_modified) BETWEEN 1 AND 128
        AND last_modified !~ '[[:cntrl:]]'
    )
);

-- Reports contain client assertions, never authenticated standings.
CREATE TABLE ea.cnc_ladder_reports (
    report_id BIGSERIAL PRIMARY KEY,
    gamename TEXT NOT NULL CHECK (gamename IN ('ccgenerals', 'ccgenzh')),
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source_ip INET NOT NULL,
    body BYTEA NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 16384)
);
CREATE INDEX cnc_ladder_reports_received_idx ON ea.cnc_ladder_reports(received_at);
