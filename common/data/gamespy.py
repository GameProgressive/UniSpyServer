"""Disposable gamespy test fixtures."""

from psycopg import Cursor


def load(cursor: Cursor) -> None:
    # Keep original SDK account IDs and leave sessions empty.
    with cursor.copy("COPY gamespy.users (id, email, password, email_verified, last_ip, last_online, created_date, banned, deleted) FROM stdin") as copy:
        copy.write(r"""1	spyguy@gamespy.com	4a7d1ed414474e4033ac29ccb8653d9b	t	\N	2022-01-19 20:01:49.828006	2022-01-19 20:01:49.828006	f	f
2	gptestc1@gptestc.com	c6d525669e64438c9aa156a0cc80cd14	t	\N	2022-01-19 20:03:44.754069	2022-01-19 20:03:44.754069	f	f
3	gptestc2@gptestc.com	c6d525669e64438c9aa156a0cc80cd14	t	\N	2022-01-19 20:03:44.761986	2022-01-19 20:03:44.761986	f	f
4	gptestc3@gptestc.com	c6d525669e64438c9aa156a0cc80cd14	t	\N	2022-01-19 20:03:44.764527	2022-01-19 20:03:44.764527	f	f
""")
    cursor.execute("SELECT setval('gamespy.users_id_seq', max(id)) FROM gamespy.users;")
    with cursor.copy("COPY gamespy.profiles (id, user_id, nick, server_flag, status, status_string, extra_info) FROM stdin") as copy:
        copy.write(r"""1	1	spyguy	0	0	I love UniSpy	{}
2	2	gptestc1	0	0	I love UniSpy	{}
3	3	gptestc2	0	0	I love UniSpy	{}
4	4	gptestc3	0	0	I love UniSpy	{}
""")
    cursor.execute("SELECT setval('gamespy.profiles_id_seq', max(id)) FROM gamespy.profiles;")
    with cursor.copy("COPY gamespy.subprofiles (id, profile_id, unique_nick, namespace_id, partner_id, product_id, game_name, cd_key_enc, firewall, port) FROM stdin") as copy:
        copy.write(r"""1	1	spyguy	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
2	2	gptestc1	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
3	3	gptestc2	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
4	4	gptestc3	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
""")
    cursor.execute("SELECT setval('gamespy.subprofiles_id_seq', max(id)) FROM gamespy.subprofiles;")
