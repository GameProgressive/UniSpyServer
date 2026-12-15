-- A stream is scoped by the console-supplied identity and server flag.
CREATE TABLE ea.crysis2_telemetry_files (
    file_id TEXT PRIMARY KEY CHECK (file_id ~ '^[0-9a-f]{64}$'),
    payload BYTEA NOT NULL CHECK (octet_length(payload) <= 67108864),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ea.crysis2_telemetry_uploads (
    upload_id UUID PRIMARY KEY,
    file_id TEXT NOT NULL REFERENCES ea.crysis2_telemetry_files(file_id),
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata JSONB NOT NULL,
    payload BYTEA NOT NULL CHECK (octet_length(payload) <= 67108864)
);

CREATE INDEX crysis2_telemetry_uploads_file_idx
    ON ea.crysis2_telemetry_uploads(file_id, received_at);

CREATE TABLE ea.crysis2_webdata (
    name TEXT PRIMARY KEY CHECK (octet_length(name) BETWEEN 1 AND 128),
    body BYTEA NOT NULL CHECK (octet_length(body) <= 1048576)
);
