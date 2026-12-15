"""PostgreSQL and Redis regression cases using only the disposable CI instance."""

import os
import unittest
from uuid import uuid4
from sqlalchemy.orm import Session
from backends.library.database.pg_orm import (
    get_engine,
    Users,
    Profiles,
    SubProfiles,
    Friendlist,
    GameStatusSnapShot,
)
from backends.protocols.gamespy.game_status.data import save_snapshot
from backends.protocols.gamespy.presence_connection_manager import tickets, social
from backends.protocols.gamespy.presence_search_player import directory
from core.contracts.base import ClientInfo
from core.contracts.game_status.exceptions import GSException
from core.contracts.presence_connection_manager.social import SocialCommand
from core.contracts.presence_connection_manager.enums import LoginType
from core.contracts.presence_connection_manager.proof import (
    generate_proof,
    SERVER_CHALLENGE,
)
from core.contracts.presence_connection_manager.requests import LoginRequest
from core.contracts.presence_connection_manager.results import LoginData
from frontends.gamespy.protocols.game_status.contracts.requests import (
    NewGameRequest,
    UpdateGameRequest,
)
from frontends.gamespy.protocols.presence_connection_manager.abstractions.contracts import (
    RequestBase,
)
from frontends.gamespy.protocols.presence_search_player.abstractions.contracts import (
    RequestBase as Search,
)


@unittest.skipUnless(
    os.getenv("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL and Redis"
)
class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)

    def test_snapshot(self):
        db = self.db
        start = NewGameRequest.gs_parse("\\newgame\\\\sesskey\\123\\connid\\4\\final\\")
        start.stream_id = uuid4().hex
        start.game_name = "gmtest"
        save_snapshot(db, start)
        save_snapshot(db, start)
        update = UpdateGameRequest.gs_parse(
            "\\updgame\\\\sesskey\\123\\done\\1\\gamedata\\score\x011\\final\\"
        )
        update.game_name = "gmtest"
        update.stream_id = uuid4().hex
        with self.assertRaises(GSException):
            save_snapshot(db, update)
        update.stream_id = start.stream_id
        save_snapshot(db, update)
        update.game_data = "ignored"
        save_snapshot(db, update)
        db.flush()
        db.expire_all()
        row = (
            db.query(GameStatusSnapShot)
            .filter(GameStatusSnapShot.game_data["stream"].astext == start.stream_id)
            .one()
        )
        self.assertEqual((row.game_data or {})["snapshot"], "score\x011")

    def test_presence_and_directory(self):
        db = self.db
        name = uuid4().hex[:12]
        user = Users(email=name + "@example.test", password="test")
        db.add(user)
        db.flush()
        a = Profiles(userid=user.id, nick=name)
        b = Profiles(userid=user.id, nick=name + "b")
        db.add_all([a, b])
        db.flush()
        sub = SubProfiles(profileid=a.id, namespaceid=12, productid=7, uniquenick=name)
        db.add_all(
            [
                sub,
                Friendlist(profileid=a.id, targetid=b.id, namespaceid=12),
                Friendlist(profileid=b.id, targetid=a.id, namespaceid=12),
            ]
        )
        db.flush()
        info = ClientInfo(client_ip="127.0.0.1", client_port=2001, server_id=uuid4())
        login = LoginRequest.model_validate(
            dict(
                command_name="login",
                operation_id=1,
                request_dict={},
                raw_request="",
                type=LoginType.UNIQUENICK_NAMESPACE_ID,
                unique_nick=name,
                namespace_id=12,
                partner_id=0,
                product_id=7,
                game_name="gmtest",
                game_port=0,
                user_challenge="test",
                response="invalid",
                user_data=name,
            )
        )
        player = LoginData(
            user_id=user.id,
            profile_id=a.id,
            subprofile_id=sub.id,
            nick=name,
            email=user.email,
            unique_nick=name,
            password_hash=user.password,
            email_verified_flag=True,
            banned_flag=False,
            namespace_id=12,
        )
        self.assertIsNone(tickets.issue(login, player))
        login.response = generate_proof(
            name, login.type, 0, "test", SERVER_CHALLENGE, user.password
        )
        token = tickets.issue(login, player)
        assert token
        self.addCleanup(tickets.store.delete, tickets.key(token))
        self.assertEqual(tickets.resolve(token), a.id)

        def act(cls, wire):
            parsed = RequestBase.gs_parse(wire + "\\final\\")
            cmd = SocialCommand(
                **parsed.model_dump(), actor=sub.id, profile=a.id, ticket=token
            )
            handler = cls(social.SocialRequest(info=info, data=cmd))
            handler._session = db
            handler._data_operate()
            handler._response_construct()
            return handler.response.result

        def search(cls, wire):
            parsed = Search.gs_parse(wire + "\\namespaceid\\12\\final\\")
            handler = cls(directory.DirectoryRequest(info=info, data=parsed))
            handler._session = db
            handler._data_operate()
            handler._response_construct()
            return handler.response.result

        self.assertTrue(
            search(
                directory.ProfileListHandler,
                f"\\profilelist\\\\searchprofileid\\{a.id}",
            ).hidden
        )
        act(
            social.UpdateProfileHandler,
            "\\updatepro\\\\publicmask\\64\\firstname\\Alice",
        )
        act(social.UpdateUserInfoHandler, "\\updateui\\\\memory\\512")
        act(social.InviteToHandler, "\\inviteto\\\\products\\7,8")
        self.assertEqual(a.extra_info["firstname"], "Alice")
        self.assertEqual(a.extra_info["memory"], 512)
        self.assertEqual(a.extra_info["invitable_products"], [7, 8])
        status = act(
            social.StatusInfoHandler, "\\statusinfo\\\\state\\2\\richstatus\\Playing"
        )
        self.assertEqual(status.recipients, [b.id])
        self.assertIn(
            a.id,
            [
                m.profile_id
                for m in search(
                    directory.PMatchHandler,
                    f"\\pmatch\\\\profileid\\{b.id}\\productid\\7",
                ).matches
            ],
        )
        self.assertEqual(
            search(
                directory.ProfileListHandler,
                f"\\profilelist\\\\searchprofileid\\{a.id}",
            ).buddies,
            [b.id],
        )
        self.assertEqual(
            act(social.BuddyMessageHandler, f"\\bm\\1\\t\\{b.id}\\msg\\hello").message,
            "hello",
        )
        self.assertTrue(act(social.BuddyMessageHandler, f"\\bm\\101\\t\\{b.id}").error)
        self.assertEqual(
            act(
                social.PlayerInviteHandler,
                f"\\pinvite\\\\profileid\\{b.id}\\productid\\7",
            ).kind,
            101,
        )
        act(social.DelBuddyHandler, f"\\delbuddy\\\\delprofileid\\{b.id}")
        self.assertTrue(act(social.BuddyMessageHandler, f"\\bm\\1\\t\\{b.id}").error)
