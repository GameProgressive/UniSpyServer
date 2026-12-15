-- Optional operator-provided pages and assets for the legacy account endpoints.
CREATE TABLE gamespy.account_web_pages (
    path text PRIMARY KEY CHECK (path IN (
        'login-gamespy/lostpassword.aspx',
        'gamespyarcade/support/reqemail.asp',
        'login-gamespy/_master/_master_gamespyid/_css/gsid_controls.css',
        'login-gamespy/_omniture/s_code.js'
    )),
    body bytea NOT NULL CHECK (octet_length(body) <= 1048576)
);

CREATE TABLE gamespy.account_web_reminders (
    user_id integer PRIMARY KEY REFERENCES gamespy.users ON DELETE CASCADE,
    next_allowed_at timestamptz NOT NULL
);

-- Store only user references. No password, mail payload or secret is queued.
CREATE TABLE gamespy.account_web_queue (
    request_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id integer NOT NULL REFERENCES gamespy.users ON DELETE CASCADE,
    requested_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX account_web_queue_user_idx ON gamespy.account_web_queue (user_id);

CREATE UNLOGGED TABLE gamespy.account_web_limits (
    client inet PRIMARY KEY,
    window_start timestamptz NOT NULL DEFAULT clock_timestamp(),
    requests integer NOT NULL DEFAULT 1
);
CREATE INDEX account_web_limits_start_idx ON gamespy.account_web_limits (window_start);
