"""Disposable gamespy test fixtures."""

from psycopg import Cursor


def load(cursor: Cursor) -> None:
    # Keep original SDK account IDs and leave sessions empty.
    with cursor.copy(
        "COPY gamespy.users (id, email, account_grant, grant_envelope, email_verified, last_ip, last_online, created_date, banned, deleted) FROM stdin"
    ) as copy:
        copy.write(
            r"""1	spyguy@gamespy.com	aa7362c9a1e7d8ac8c1317ac880cb91e1b8c345e05c16ff4ceda818ebe3c4104	b6d4152e58130ef4949cc16f6cfeb307914b79ea88588eafef5d70bf9ee09b79ff4df7b07a876f51cdc8cc740d4ebea6b71b443e54aaad8c013f09a4aa54499dd3a21b33cd642a41e0904072	t	\N	2022-01-19 20:01:49.828006	2022-01-19 20:01:49.828006	f	f
2	gptestc1@gptestc.com	d004166c6e1420c8926bbf9af675c80825cce7af977324e38cc27fc1543fad18	0fd191eda4dfae747457e76306f866cbb0bc5c5256577bafc7a328b32fdcf0431c36c114c967beef80997f6eeeed5c9d2596200de29f65287736d1d1842c23c400f897d7d7e0de55effd505e	t	\N	2022-01-19 20:03:44.754069	2022-01-19 20:03:44.754069	f	f
3	gptestc2@gptestc.com	9ee6ced8c0ddc44509a2ec626888518dd087758ed6572889f44c7f4a3e5a7921	9473e2e42abd3e00f4c0e47da1e17e79837a79302a45e4a5f30bb2f99bb632cd6dfa675aeb1a55b7bb047c2ef8475954d2953d26d281788d984dbe2fc8fbf45191e55b15589a55c6032273fc	t	\N	2022-01-19 20:03:44.761986	2022-01-19 20:03:44.761986	f	f
4	gptestc3@gptestc.com	1a50080f2173f58b2f8ccb56d9e8343dcd8b3376967771224c7bd13bbd18ea7b	3475d817b0907d5b858002999da8ec2bd423c337c898411183acdaa52a1ab85e62aca9421e3c5d90273000f4181a71b70b717780a54ac52e4f2eedf34dd1d4e5d18d1c474eca71002e2aa406	t	\N	2022-01-19 20:03:44.764527	2022-01-19 20:03:44.764527	f	f
"""
        )
    cursor.execute("SELECT setval('gamespy.users_id_seq', max(id)) FROM gamespy.users;")
    with cursor.copy(
        "COPY gamespy.profiles (id, user_id, nick, server_flag, status, status_string, extra_info) FROM stdin"
    ) as copy:
        copy.write(r"""1	1	spyguy	0	0	I love UniSpy	{}
2	2	gptestc1	0	0	I love UniSpy	{}
3	3	gptestc2	0	0	I love UniSpy	{}
4	4	gptestc3	0	0	I love UniSpy	{}
""")
    cursor.execute(
        "SELECT setval('gamespy.profiles_id_seq', max(id)) FROM gamespy.profiles;"
    )
    with cursor.copy(
        "COPY gamespy.subprofiles (id, profile_id, unique_nick, namespace_id, partner_id, product_id, game_name, cd_key_enc, firewall, port) FROM stdin"
    ) as copy:
        copy.write(r"""1	1	spyguy	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
2	2	gptestc1	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
3	3	gptestc2	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
4	4	gptestc3	1	1	1	gmtests	00000a308fd86a7eb92cbc8322b03a36	0	8080
""")
    cursor.execute(
        "SELECT setval('gamespy.subprofiles_id_seq', max(id)) FROM gamespy.subprofiles;"
    )
