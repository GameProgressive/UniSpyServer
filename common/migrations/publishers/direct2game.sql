-- Direct2Game catalogs belong to the operator. An empty database publishes no items.
CREATE TABLE gamespy.direct2game_stores (
    game_id BIGINT NOT NULL CHECK (game_id BETWEEN 0 AND 4294967295),
    version BIGINT NOT NULL CHECK (version BETWEEN 0 AND 4294967295),
    region VARCHAR(32) NOT NULL DEFAULT '',
    access_token VARCHAR(256) NOT NULL DEFAULT '',
    status_id INTEGER NOT NULL DEFAULT 10 CHECK (status_id >= 0),
    extensions JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(extensions)='object'),
    PRIMARY KEY(game_id,version,region,access_token)
);

CREATE TABLE gamespy.direct2game_items (
    game_id BIGINT NOT NULL,
    version BIGINT NOT NULL,
    region VARCHAR(32) NOT NULL DEFAULT '',
    access_token VARCHAR(256) NOT NULL DEFAULT '',
    item_id BIGINT NOT NULL CHECK (item_id BETWEEN 0 AND 4294967295),
    external_id TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    price_cents BIGINT NOT NULL DEFAULT 0 CHECK (price_cents >= 0),
    tax_cents BIGINT NOT NULL DEFAULT 0 CHECK (tax_cents >= 0),
    culture_code VARCHAR(32) NOT NULL DEFAULT '',
    currency_code VARCHAR(16) NOT NULL DEFAULT '',
    release_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    file_size_bytes BIGINT NOT NULL DEFAULT 0 CHECK (file_size_bytes >= 0),
    publisher TEXT NOT NULL DEFAULT '',
    developer TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    package_id BIGINT CHECK (package_id BETWEEN 0 AND 4294967295),
    categories TEXT[] NOT NULL DEFAULT '{}',
    images TEXT[] NOT NULL DEFAULT '{}',
    extensions JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(extensions)='object'),
    PRIMARY KEY(game_id,item_id),
    UNIQUE(game_id,package_id),
    FOREIGN KEY(game_id,version,region,access_token)
        REFERENCES gamespy.direct2game_stores ON DELETE CASCADE
);
CREATE INDEX direct2game_catalog ON gamespy.direct2game_items(game_id,version,region,access_token);

CREATE TABLE gamespy.direct2game_downloads (
    game_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    download_url_id BIGINT NOT NULL CHECK (download_url_id BETWEEN 0 AND 4294967295),
    file_id BIGINT NOT NULL CHECK (file_id BETWEEN 0 AND 4294967295),
    sequence INTEGER NOT NULL DEFAULT 1 CHECK (sequence >= 0),
    name TEXT NOT NULL,
    asset_type TEXT NOT NULL DEFAULT '',
    version REAL NOT NULL CHECK (version>=0 AND version<'Infinity'::real),
    url TEXT NOT NULL,
    headers JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(headers)='object'),
    requirement TEXT NOT NULL DEFAULT 'OPTIONAL'
        CHECK (requirement IN ('FORCED','MANDATORY','OPTIONAL')),
    PRIMARY KEY(game_id,item_id,download_url_id),
    UNIQUE(game_id,file_id),
    FOREIGN KEY(game_id,item_id) REFERENCES gamespy.direct2game_items ON DELETE CASCADE
);

-- Operator-provisioned account labels and fulfillment states only. No payment credentials.
CREATE TABLE gamespy.direct2game_accounts (
    profile_id INTEGER NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    game_id BIGINT NOT NULL,
    account_id INTEGER NOT NULL CHECK (account_id BETWEEN 0 AND 2147483646),
    label TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL DEFAULT '2038-01-19 03:14:07+00',
    valid BOOLEAN NOT NULL DEFAULT TRUE,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    status_code INTEGER NOT NULL DEFAULT 1 CHECK (status_code IN (1,60,61,63)),
    PRIMARY KEY(profile_id,game_id,account_id)
);
CREATE TABLE gamespy.direct2game_entitlements (
    profile_id INTEGER NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    game_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    quantity BIGINT NOT NULL DEFAULT 1 CHECK (quantity BETWEEN 1 AND 4294967295),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    licenses JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(licenses)='object'),
    included_items BIGINT[] NOT NULL DEFAULT '{}',
    activation_code TEXT,
    PRIMARY KEY(profile_id,game_id,item_id),
    FOREIGN KEY(game_id,item_id) REFERENCES gamespy.direct2game_items ON DELETE CASCADE
);

-- Snapshot the ordered lines in minor units. Row locks serialize retries and state transitions.
CREATE TABLE gamespy.direct2game_orders (
    root_order_id VARCHAR(36) PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES gamespy.profiles(id) ON DELETE CASCADE,
    game_id BIGINT NOT NULL,
    quoted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    quote JSONB NOT NULL,
    quote_status INTEGER NOT NULL,
    line_status INTEGER[] NOT NULL,
    purchase JSONB,
    purchased_at TIMESTAMPTZ,
    purchase_status INTEGER,
    owned_ids BIGINT[] NOT NULL DEFAULT '{}',
    CHECK ((purchase IS NULL)=(purchased_at IS NULL)),
    CHECK ((purchase IS NULL)=(purchase_status IS NULL)),
    CHECK (cardinality(owned_ids)=0 OR purchase_status IS NOT DISTINCT FROM 1)
);
CREATE INDEX direct2game_order_lookup ON gamespy.direct2game_orders(profile_id,game_id,quoted_at DESC);
CREATE INDEX direct2game_order_history ON gamespy.direct2game_orders(profile_id,game_id,purchased_at)
    WHERE purchased_at IS NOT NULL;
CREATE VIEW gamespy.direct2game_owned AS
    SELECT DISTINCT profile_id,game_id,unnest(owned_ids) AS item_id
    FROM gamespy.direct2game_orders WHERE purchase_status=1;
