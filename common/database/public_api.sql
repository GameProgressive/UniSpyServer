CREATE SCHEMA public_api;

CREATE TABLE public_api.catalog (
    game_id integer NOT NULL,
    title text,
    release_year integer,
    genre text,
    studio text,
    description text,
    cover_url text,
    platforms text[] DEFAULT '{}'::text[] NOT NULL,
    aliases text[] DEFAULT '{}'::text[] NOT NULL,
    services text[] DEFAULT '{GameSpy}'::text[] NOT NULL,
    featured boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE VIEW public_api.games AS
 SELECT DISTINCT ON ((lower((g.game_name)::text))) g.game_id,
    lower((g.game_name)::text) AS slug,
    g.game_name,
    COALESCE(c.title, NULLIF((g.description)::text, ''::text), (g.game_name)::text) AS title,
    c.release_year,
    c.genre,
    c.studio,
    c.description,
    c.cover_url,
    c.platforms,
    c.aliases,
    c.services,
    c.featured,
    c.created_at,
    c.updated_at
   FROM (gamespy.games g
     LEFT JOIN public_api.catalog c USING (game_id))
  WHERE ((NOT g.disabled) AND ((g.game_name)::text <> ''::text))
  ORDER BY (lower((g.game_name)::text)), c.game_id, g.game_id;

CREATE TABLE public_api.profile_claims (
    id bigint NOT NULL,
    subject text NOT NULL,
    profile_id integer NOT NULL,
    subprofile_id integer NOT NULL,
    claimed_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT profile_claims_subject_check CHECK (((length(subject) >= 1) AND (length(subject) <= 255)))
);

ALTER TABLE public_api.profile_claims ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public_api.profile_claims_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE VIEW public_api.servers AS
 SELECT s.id,
    g.slug,
    g.title,
    s.game_name,
    s.listing AS data,
    s.update_time
   FROM (gamespy.game_server_caches s
     JOIN public_api.games g ON ((g.slug = lower((s.game_name)::text))))
  WHERE (s.available AND (s.status <> 2) AND (s.update_time >= (LOCALTIMESTAMP - '00:05:00'::interval)));

ALTER TABLE ONLY public_api.catalog
    ADD CONSTRAINT catalog_pkey PRIMARY KEY (game_id);

ALTER TABLE ONLY public_api.profile_claims
    ADD CONSTRAINT profile_claims_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public_api.profile_claims
    ADD CONSTRAINT profile_claims_profile_id_key UNIQUE (profile_id);

CREATE INDEX profile_claims_subject ON public_api.profile_claims USING btree (subject, claimed_at);
