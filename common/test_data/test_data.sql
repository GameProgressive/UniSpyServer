-- Load once after common/init.sql in a disposable test database.
\set ON_ERROR_STOP on
BEGIN;

-- Original GameSpy SDK accounts. Sessions start empty.
COPY gamespy.users (id, email, password, email_verified, last_ip, last_online, created_date, banned, deleted) FROM stdin;
1	spyguy@gamespy.com	4a7d1ed414474e4033ac29ccb8653d9b	t	\N	2022-01-19 20:01:49.828006	2022-01-19 20:01:49.828006	f	f
2	gptestc1@gptestc.com	c6d525669e64438c9aa156a0cc80cd14	t	\N	2022-01-19 20:03:44.754069	2022-01-19 20:03:44.754069	f	f
3	gptestc2@gptestc.com	c6d525669e64438c9aa156a0cc80cd14	t	\N	2022-01-19 20:03:44.761986	2022-01-19 20:03:44.761986	f	f
4	gptestc3@gptestc.com	c6d525669e64438c9aa156a0cc80cd14	t	\N	2022-01-19 20:03:44.764527	2022-01-19 20:03:44.764527	f	f
\.
SELECT setval('gamespy.users_id_seq', max(id)) FROM gamespy.users;

COPY gamespy.profiles (id, user_id, nick, server_flag, status, status_string, extra_info) FROM stdin;
1	1	spyguy	0	0	I love UniSpy	{}
2	2	gptestc1	0	0	I love UniSpy	{}
3	3	gptestc2	0	0	I love UniSpy	{}
4	4	gptestc3	0	0	I love UniSpy	{}
\.
SELECT setval('gamespy.profiles_id_seq', max(id)) FROM gamespy.profiles;

COPY gamespy.subprofiles (id, profile_id, unique_nick, namespace_id, partner_id, product_id, game_name, cd_key_enc, firewall, port) FROM stdin;
1	1	spyguy	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
2	2	gptestc1	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
3	3	gptestc2	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
4	4	gptestc3	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
\.
SELECT setval('gamespy.subprofiles_id_seq', max(id)) FROM gamespy.subprofiles;

-- Both formats contain the synthetic message 'Welcome to UniSpy.' only.
INSERT INTO activision.th_assets (host, path, body) VALUES
    ('www.thugonline.com','/motd.txt','2039516426 0 Welcome to UniSpy.'),
    ('www.thug2online.com','/motd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex')),
    ('www.thug2online.com','/testmotd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex'));

INSERT INTO team17.content_resources (title_key, host, path, body) VALUES
    ('worms3','www.team17.com','/gamespy/web/motd/1073/english',E'Welcome to UniSpy.\r\n'),
    ('wormsforts','www.team17.com','/gamespy/wormsforts/motd/70/english',E'Welcome to UniSpy.\r\n');

COMMIT;
