-- Every brigade belongs to a game. Built-in role numbers are local to a brigade.
CREATE TABLE gamespy.brigades_groups (
    brigade_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id integer NOT NULL REFERENCES gamespy.games(game_id),
    name text NOT NULL,
    tag text NOT NULL,
    url text NOT NULL,
    creator_id integer NOT NULL REFERENCES gamespy.profiles,
    leader_id integer NOT NULL REFERENCES gamespy.profiles,
    recruiting integer NOT NULL CHECK (recruiting BETWEEN 0 AND 3),
    motd text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    disbanded_at timestamptz
);
CREATE UNIQUE INDEX brigades_names ON gamespy.brigades_groups(game_id,lower(name)) WHERE disbanded_at IS NULL;
CREATE UNIQUE INDEX brigades_tags ON gamespy.brigades_groups(game_id,lower(tag)) WHERE disbanded_at IS NULL;

CREATE TABLE gamespy.brigades_roles (
    brigade_id integer NOT NULL REFERENCES gamespy.brigades_groups ON DELETE CASCADE,
    role_id integer NOT NULL,
    name text NOT NULL,
    is_default boolean NOT NULL DEFAULT false,
    entitlements integer[] NOT NULL DEFAULT '{}',
    PRIMARY KEY(brigade_id, role_id)
);
CREATE UNIQUE INDEX brigades_default_role ON gamespy.brigades_roles(brigade_id) WHERE is_default;

CREATE TABLE gamespy.brigades_members (
    member_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    brigade_id integer NOT NULL,
    role_id integer NOT NULL,
    profile_id integer NOT NULL REFERENCES gamespy.profiles,
    nickname text NOT NULL,
    title text NOT NULL DEFAULT '',
    status integer NOT NULL,
    added_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (brigade_id,role_id) REFERENCES gamespy.brigades_roles,
    UNIQUE (brigade_id,profile_id)
);
CREATE INDEX brigades_members_by_profile ON gamespy.brigades_members(profile_id);

CREATE TABLE gamespy.brigades_history (
    entry_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    brigade_id integer NOT NULL REFERENCES gamespy.brigades_groups ON DELETE CASCADE,
    actor_id bigint NOT NULL,
    target_id bigint NOT NULL DEFAULT 0,
    access_level integer NOT NULL CHECK (access_level BETWEEN 1 AND 31),
    action text NOT NULL,
    notes text NOT NULL,
    actor_name text NOT NULL,
    target_name text NOT NULL,
    match_id bigint NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX brigades_history_by_group ON gamespy.brigades_history(brigade_id,entry_id);
CREATE INDEX brigades_history_by_match ON gamespy.brigades_history(match_id) WHERE match_id>0;

-- Delivery is intentionally local. No SMTP credentials or outbound email here.
CREATE TABLE gamespy.brigades_messages (
    message_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    brigade_id integer NOT NULL REFERENCES gamespy.brigades_groups ON DELETE CASCADE,
    sender_id integer NOT NULL REFERENCES gamespy.profiles,
    recipient_id integer NOT NULL REFERENCES gamespy.profiles,
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
