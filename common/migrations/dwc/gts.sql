-- One-use GameStats challenges are shared by GTS and Plaza. Each URL has
-- its own challenge, including distinct generation prefixes.
CREATE TABLE dwc.pkmn_wrapper_tokens (
    path text NOT NULL,
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    token varchar(32) NOT NULL,
    expires_at bigint NOT NULL,
    PRIMARY KEY (path, pid)
);
CREATE INDEX pkmn_wrapper_expiry ON dwc.pkmn_wrapper_tokens (expires_at);

CREATE TABLE dwc.gts_profiles (
    generation smallint NOT NULL CHECK (generation IN (4,5)),
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    body bytea CHECK (octet_length(body) = 100),
    last_search bigint,
    updated_at bigint NOT NULL,
    PRIMARY KEY (generation, pid)
);

-- Pending deposits and outgoing offers expire independently. An offer
-- references a particular listing, never a later deposit by the same PID.
CREATE TABLE dwc.gts_pending (
    generation smallint NOT NULL CHECK (generation IN (4,5)),
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    exchange boolean NOT NULL,
    trade_id bigint,
    body bytea NOT NULL CHECK (octet_length(body) = CASE generation WHEN 4 THEN 292 ELSE 296 END),
    created_at bigint NOT NULL,
    CHECK (exchange = (trade_id IS NOT NULL)),
    PRIMARY KEY (generation, pid, exchange)
);
CREATE INDEX gts_pending_expiry ON dwc.gts_pending (created_at);

CREATE TABLE dwc.gts_records (
    trade_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    generation smallint NOT NULL CHECK (generation IN (4,5)),
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    body bytea NOT NULL CHECK (octet_length(body) = CASE generation WHEN 4 THEN 292 ELSE 296 END),
    deposited_at bigint NOT NULL,
    exchanged boolean NOT NULL DEFAULT false,
    locked_by bigint,
    locked_until bigint,
    CHECK ((locked_by IS NULL) = (locked_until IS NULL)),
    UNIQUE (generation, pid)
);
-- The species is the little-endian word at 0xEC in both generations.
CREATE INDEX gts_search ON dwc.gts_records
    (generation, (get_byte(body,236) + get_byte(body,237) * 256), deposited_at DESC, trade_id DESC)
    WHERE NOT exchanged;

CREATE TABLE dwc.gts_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trade_id bigint NOT NULL,
    generation smallint NOT NULL CHECK (generation IN (4,5)),
    pid bigint NOT NULL,
    partner_pid bigint,
    action text NOT NULL CHECK (action IN ('offered', 'received', 'withdrawn')),
    body bytea NOT NULL CHECK (octet_length(body) = CASE generation WHEN 4 THEN 292 ELSE 296 END),
    created_at bigint NOT NULL
);

CREATE TABLE dwc.gts_battle (
    generation smallint NOT NULL CHECK (generation IN (4,5)),
    pid bigint NOT NULL CHECK (pid BETWEEN 0 AND 4294967295),
    rank smallint NOT NULL CHECK (rank BETWEEN 0 AND 9),
    room smallint NOT NULL CHECK (room BETWEEN 0 AND 49),
    wins smallint NOT NULL CHECK (wins BETWEEN 1 AND 7),
    position smallint NOT NULL CHECK (position BETWEEN 0 AND 4095),
    body bytea NOT NULL CHECK (octet_length(body) = CASE generation WHEN 4 THEN 228 ELSE 240 END),
    leader bytea CHECK (octet_length(leader) = 34),
    led_at timestamptz,
    CHECK ((leader IS NULL) = (led_at IS NULL)),
    PRIMARY KEY (generation, rank, room, pid),
    UNIQUE (generation, rank, room, position) DEFERRABLE INITIALLY DEFERRED
);
