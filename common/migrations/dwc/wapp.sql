CREATE TABLE dwc.wapp_assets (
    path text PRIMARY KEY CHECK (octet_length(path) BETWEEN 1 AND 240
        AND path !~ '[\\[:cntrl:]]' AND path !~ '(^|/)\.{1,2}(/|$)'),
    content_type text NOT NULL CHECK (char_length(content_type) BETWEEN 1 AND 128
        AND content_type !~ '[[:cntrl:]]'),
    etag text NOT NULL CHECK (etag ~ '^"[0-9a-f]{64}"$'),
    last_modified timestamptz NOT NULL,
    body bytea NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 16777216),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
