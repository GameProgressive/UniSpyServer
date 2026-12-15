CREATE TABLE dwc.wc24_accounts (
    mlid text PRIMARY KEY CHECK (mlid ~ '^w[0-9]{16}$'),
    password_hash text NOT NULL,
    mlchkid_hash text NOT NULL UNIQUE,
    disabled boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dwc.wc24_mail (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sender_mlid text NOT NULL,
    recipient_mlid text NOT NULL REFERENCES dwc.wc24_accounts ON DELETE CASCADE,
    message_id text,
    metadata jsonb NOT NULL,
    body bytea NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 203776),
    created_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz,
    UNIQUE (recipient_mlid, message_id)
);
CREATE INDEX wc24_mail_recipient ON dwc.wc24_mail(recipient_mlid, id);
CREATE INDEX wc24_mail_delivery ON dwc.wc24_mail(recipient_mlid, id) WHERE delivered_at IS NOT NULL;

CREATE TABLE dwc.wc24_download_content (
    content_key text PRIMARY KEY,
    content_type text NOT NULL,
    body bytea NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 512000),
    etag text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dwc.wc24_download_tasks (
    task_id text PRIMARY KEY,
    content_key text NOT NULL REFERENCES dwc.wc24_download_content ON DELETE CASCADE,
    owner_mlid text REFERENCES dwc.wc24_accounts ON DELETE CASCADE,
    settings jsonb NOT NULL
);
CREATE INDEX wc24_download_owner ON dwc.wc24_download_tasks (owner_mlid);
CREATE INDEX wc24_download_key ON dwc.wc24_download_tasks (content_key);
