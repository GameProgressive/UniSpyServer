-- A title can publish independently in the two Nintendo service environments.
CREATE TABLE dwc.dls1_policies (
    environment text NOT NULL DEFAULT 'development' CHECK (environment IN ('development', 'production')),
    gamecd text NOT NULL CHECK (gamecd ~ '^[0-9A-Z]{4}$'),
    selection_mode text NOT NULL CHECK (selection_mode IN ('standard', 'token_date_single')),
    force_single_count boolean NOT NULL DEFAULT false,
    password_hash text CHECK (password_hash ~ '^[0-9a-f]{64}$'),
    enabled boolean NOT NULL DEFAULT true,
    PRIMARY KEY (environment, gamecd)
);

-- The body length is computed on read. No client-supplied file size is trusted.
CREATE TABLE dwc.dls1_content (
    environment text NOT NULL CHECK (environment IN ('development', 'production')),
    gamecd text NOT NULL CHECK (gamecd ~ '^[0-9A-Z]{4}$'),
    filename text NOT NULL CHECK (char_length(filename) BETWEEN 1 AND 32
        AND filename NOT IN ('.', '..') AND filename !~ '[/\\[:cntrl:]]'),
    description text NOT NULL CHECK (char_length(description) <= 136 AND description !~ '[[:cntrl:]]'),
    attr1 text NOT NULL CHECK (char_length(attr1) <= 10 AND attr1 !~ '[[:cntrl:]]'),
    attr2 text NOT NULL CHECK (char_length(attr2) <= 10 AND attr2 !~ '[[:cntrl:]]'),
    attr3 text NOT NULL CHECK (char_length(attr3) <= 10 AND attr3 !~ '[[:cntrl:]]'),
    starts_at bigint,
    ends_at bigint,
    body bytea NOT NULL CHECK (octet_length(body) <= 3145728),
    CHECK (starts_at <= ends_at),
    PRIMARY KEY (environment, gamecd, filename)
);
