BEGIN;
CREATE TABLE IF NOT EXISTS gamespy.login_tickets (
    ticket_hash TEXT PRIMARY KEY,
    profile_id INTEGER NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS login_tickets_expiry ON gamespy.login_tickets(expires_at);
CREATE TABLE IF NOT EXISTS common.partner_request_nonces (
    nonce_hash TEXT PRIMARY KEY,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS partner_request_nonces_expiry ON common.partner_request_nonces(expires_at);
CREATE TABLE IF NOT EXISTS gamespy.peerchat_relay_allocations (
    channel TEXT PRIMARY KEY,
    allocation TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS peerchat_relay_allocations_expiry ON gamespy.peerchat_relay_allocations(expires_at);
CREATE TABLE IF NOT EXISTS common.broker_events (
    id UUID PRIMARY KEY,
    topic TEXT NOT NULL,
    payload TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (clock_timestamp() + interval '5 minutes')
);
CREATE INDEX IF NOT EXISTS broker_events_expiry ON common.broker_events(expires_at);
COMMIT;
