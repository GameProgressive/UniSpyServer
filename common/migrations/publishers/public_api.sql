-- Optional editorial fields. Protocol secrets never enter the public views.
CREATE TABLE public_api.catalog (
    game_id integer PRIMARY KEY REFERENCES gamespy.games ON DELETE CASCADE,
    title text,
    release_year integer,
    genre text, studio text, description text, cover_url text,
    platforms text[] NOT NULL DEFAULT '{}',
    aliases text[] NOT NULL DEFAULT '{}',
    services text[] NOT NULL DEFAULT '{GameSpy}',
    featured boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public_api.profile_claims (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subject text NOT NULL CHECK (length(subject) BETWEEN 1 AND 255),
    profile_id integer UNIQUE NOT NULL REFERENCES gamespy.profiles ON DELETE CASCADE,
    subprofile_id integer NOT NULL REFERENCES gamespy.subprofiles ON DELETE CASCADE,
    claimed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX profile_claims_subject ON public_api.profile_claims(subject,claimed_at);
CREATE VIEW public_api.games AS
SELECT DISTINCT ON (lower(g.game_name)) g.game_id, lower(g.game_name) AS slug,
       g.game_name, coalesce(c.title, nullif(g.description,''),g.game_name) AS title,
       c.release_year,c.genre,c.studio,c.description,c.cover_url,c.platforms,c.aliases,
       c.services,c.featured,c.created_at,c.updated_at
FROM gamespy.games g LEFT JOIN public_api.catalog c USING (game_id)
WHERE NOT g.disabled AND g.game_name <> ''
ORDER BY lower(g.game_name), c.game_id NULLS LAST, g.game_id;
CREATE VIEW public_api.servers AS
SELECT s.id, g.slug, g.title, s.game_name, s.data, s.update_time
FROM gamespy.game_server_caches s JOIN public_api.games g ON g.slug=lower(s.game_name)
WHERE s.available AND s.status<>2 AND s.update_time >= localtimestamp - interval '5 minutes';
