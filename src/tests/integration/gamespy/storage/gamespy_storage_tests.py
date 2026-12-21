"""PostgreSQL regression cases using only the disposable CI instance."""

import unittest
from uuid import uuid4

from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    Blacklist,
    Friendlist,
    GameStatusSnapShot,
    Profiles,
    SubProfiles,
    Users,
    get_engine,
)
from backends.protocols.gamespy.game_status.data import save_snapshot
from backends.protocols.gamespy.presence_connection_manager import social, tickets
from backends.protocols.gamespy.presence_search_player import directory
from core.contracts.base import ClientInfo
from core.contracts.game_status.exceptions import GSException
from core.contracts.presence_connection_manager.enums import LoginType
from core.contracts.presence_connection_manager.proof import (
    SERVER_CHALLENGE,
)
from frontends.verification.login import (
    generate_proof,
)
from core.contracts.presence_connection_manager.requests import LoginRequest
from core.contracts.presence_connection_manager.results import LoginData
from core.contracts.presence_connection_manager.social import SocialCommand
from core.settings import runtime_options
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
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
    "requires disposable PostgreSQL",
)
class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)

    def test_ticket_follows_request_transaction(self):
        token = uuid4().hex[:24]
        with Session(get_engine()) as observer:
            with (
                self.assertRaisesRegex(RuntimeError, "request failed"),
                self.db.begin(),
            ):
                tickets.save(token, 42, self.db)
                self.assertEqual(tickets.resolve(token, self.db), 42)
                self.assertIsNone(tickets.resolve(token, observer))
                raise RuntimeError("request failed")
            self.assertIsNone(tickets.resolve(token, observer))
        with self.db.begin():
            tickets.save(token, 42, self.db)
            tickets.revoke(token, self.db)
            self.assertIsNone(tickets.resolve(token, self.db))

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
        self.assertEqual(row.game_data["fields"], {"score": "1"})
        self.assertNotIn("snapshot", row.game_data)

    def test_presence_and_directory(self):
        db = self.db
        name = uuid4().hex[:12]
        user = Users(email=name + "@example.test", password="test")
        db.add(user)
        db.flush()
        a = Profiles(user_id=user.id, nick=name)
        b = Profiles(user_id=user.id, nick=name + "b")
        db.add_all([a, b])
        db.flush()
        sub = SubProfiles(
            profile_id=a.id, namespace_id=12, product_id=7, unique_nick=name
        )
        db.add_all(
            [
                sub,
                Friendlist(profile_id=a.id, target_id=b.id, namespace_id=12),
                Friendlist(profile_id=b.id, target_id=a.id, namespace_id=12),
            ]
        )
        db.flush()
        info = ClientInfo(client_ip="127.0.0.1", client_port=2001, server_id=uuid4())
        login = LoginRequest.model_validate(
            {
                "command_name": "login",
                "operation_id": 1,
                "request_dict": {},
                "raw_request": "",
                "type": LoginType.UNIQUENICK_NAMESPACE_ID,
                "unique_nick": name,
                "namespace_id": 12,
                "partner_id": 0,
                "product_id": 7,
                "game_name": "gmtest",
                "game_port": 0,
                "user_challenge": "test",
                "response": "invalid",
                "user_data": name,
            }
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
        self.assertIsNone(tickets.issue(login, player, self.db))
        login.response = generate_proof(
            name, login.type, 0, "test", SERVER_CHALLENGE, user.password
        )
        from frontends.verification.login import prepare_login
        from unittest.mock import patch

        with patch(
            "frontends.verification.local.credential", return_value=user.password
        ):
            prepare_login(login)
        import secrets

        login.issued_token = secrets.token_urlsafe(16) + "__"
        token = tickets.issue(login, player, self.db)
        assert token
        self.addCleanup(db.rollback)
        self.assertEqual(tickets.resolve(token, self.db), a.id)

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
        for owner, target, namespace in [
            (a.id, b.id, 12),
            (b.id, a.id, 12),
            (b.id, a.id, 19),
        ]:
            edge = Blacklist(profile_id=owner, target_id=target, namespace_id=namespace)
            db.add(edge)
            db.flush()
            message = act(social.BuddyMessageHandler, f"\\bm\\1\\t\\{b.id}\\msg\\hello")
            if namespace == 12:
                self.assertEqual(message.error, 0x901)
                self.assertFalse(message.recipients)
            else:
                self.assertEqual(message.recipients, [b.id])
            db.delete(edge)
            db.flush()
        self.assertTrue(act(social.BuddyMessageHandler, f"\\bm\\101\\t\\{b.id}").error)
        self.assertEqual(
            act(
                social.PlayerInviteHandler,
                f"\\pinvite\\\\profileid\\{b.id}\\productid\\7",
            ).kind,
            101,
        )
        self.assertEqual(act(social.QuietHandler, r"\quiet\-1").quiet_flags, 0xFFFFFFFF)
        revoke = f"\\revoke\\\\profileid\\{b.id}"
        self.assertEqual(act(social.RevokeHandler, revoke).kind, 6)
        self.assertEqual(act(social.RevokeHandler, revoke).error, 0xF01)
        self.assertEqual(
            act(social.DeleteProfileHandler, r"\delprofile\\namespaceid\19").error,
            0xC00,
        )
        self.assertEqual(
            act(social.DeleteProfileHandler, r"\delprofile\\id\1").error, 0xC01
        )
        act(social.DelBuddyHandler, f"\\delbuddy\\\\delprofileid\\{b.id}")
        self.assertTrue(act(social.BuddyMessageHandler, f"\\bm\\1\\t\\{b.id}").error)

        db.add(SubProfiles(profile_id=b.id, namespace_id=12))
        db.flush()
        self.assertEqual(
            act(social.DeleteProfileHandler, r"\delprofile\\id\2").error, 0
        )
        self.assertIsNone(db.get(SubProfiles, sub.id))

    def test_peerchat_ticket_invite_and_relay(self):
        from backends.library.database.pg_orm import (
            ChatChannelCaches,
            ChatChannelUserCaches,
            ChatUserCaches,
            RelayServerCaches,
        )
        from backends.protocols.gamespy.chat import handlers, requests
        from core.contracts.chat.exceptions import (
            LoginFailedException,
            NoSuchChannelException,
        )
        from frontends.gamespy.protocols.chat.contracts import requests as wire

        db = self.db
        name = uuid4().hex[:12]
        channel = "#" + name
        info = ClientInfo(server_id=uuid4(), client_ip="127.0.0.1", client_port=21901)
        user = Users(email=name + "@example.test", password="test")
        db.add(user)
        db.flush()
        player = Profiles(user_id=user.id, nick=name)
        db.add(player)
        db.flush()
        token = uuid4().hex[:24]

        def run(cls, envelope):
            handler = cls(envelope)
            handler._session = db
            handler._request_check()
            handler._data_operate()
            handler._response_construct()
            return handler.response

        login = requests.LoginPreAuthRequest(
            info=info,
            data=wire.LoginPreAuthRequest.gs_parse(f"LOGINPREAUTH {token} challenge"),
        )
        with self.assertRaises(LoginFailedException):
            run(handlers.LoginPreAuthHandler, login)
        tickets.save(token, player.id, self.db, ttl=60)
        self.addCleanup(db.rollback)
        self.assertEqual(
            run(handlers.LoginPreAuthHandler, login).result.profile_id, player.id
        )
        tickets.revoke(token, self.db)
        self.assertIsNone(tickets.resolve(token, self.db))
        relay = requests.GetUdpRelayRequest(
            info=info, data=wire.GetUdpRelayRequest.gs_parse(f"GETUDPRELAY {channel}")
        )
        with self.assertRaises(NoSuchChannelException):
            run(handlers.GetUdpRelayHandler, relay)
        room = ChatChannelCaches(
            channel_name=channel,
            server_id=info.server_id,
            creator=name,
            game_name="gmtest",
            room_name=name,
            group_id=0,
            max_num_user=10,
        )
        db.add(room)
        db.add(
            ChatUserCaches(
                server_id=info.server_id,
                nick_name=name + "b",
                user_name="peer",
                remote_ip=info.client_ip,
                remote_port=21902,
            )
        )
        db.flush()
        db.add(
            ChatChannelUserCaches(
                nick_name=name,
                user_name="host",
                channel_name=channel,
                server_id=info.server_id,
                role="owner",
                member_modes=["voice"],
                remote_ip=info.client_ip,
                remote_port=info.client_port,
            )
        )
        db.add(
            RelayServerCaches(
                server_id=info.server_id,
                public_ip="127.0.0.1",
                public_port=21600,
                client_count=0,
            )
        )
        db.flush()
        invitation = requests.InviteRequest(
            info=info, data=wire.InviteRequest.gs_parse(f"INVITE {name}b :{channel}")
        )
        run(handlers.InviteHandler, invitation)
        db.flush()
        db.refresh(room)
        self.assertIn(name + "b", room.invitations)
        allocation = run(handlers.GetUdpRelayHandler, relay).result.allocation
        self.assertTrue(allocation)
        self.assertEqual(
            allocation, run(handlers.GetUdpRelayHandler, relay).result.allocation
        )
