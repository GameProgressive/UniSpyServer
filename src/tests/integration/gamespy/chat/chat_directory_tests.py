from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backends.library.abstractions import handler_base
from backends.library.database.pg_orm import (
    ChatChannelCaches,
    ChatChannelUserCaches,
    get_engine,
)
from backends.protocols.gamespy.chat import handlers
from backends.routers.home import app
from core.configs import CONFIG
from core.contracts.chat.messages import (
    KickNotification,
    PrivateNotification,
    chat_event,
)
from core.log_manager import LogWriter
from core.settings import runtime_options
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.encryption.gs_encryption import ChatCrypt
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.tcp_handler import TcpConnection
from frontends.gamespy.protocols.chat.applications.client import Client


@skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class ChatDirectoryTests(TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.object(handler_base, "get_engine", return_value=self.db.connection())
        )
        # Each simulated HTTP request gets its own savepoint. Expected error
        # replies roll back that request only, leaving the test transaction intact.
        self.enterContext(
            patch.object(
                handler_base,
                "Session",
                side_effect=lambda conn: Session(
                    conn, join_transaction_mode="create_savepoint"
                ),
            )
        )
        self.enterContext(patch.object(Client, "pool", {}))
        self.enterContext(patch.object(Client, "channel_pool", {}))
        self.http = TestClient(app)
        self.addCleanup(self.http.close)
        self.enterContext(patch.object(backend, "post", side_effect=self.http.post))
        self.broker = Mock()
        self.manager = Mock()
        self.enterContext(
            patch.object(handlers, "get_brocker", return_value=self.broker)
        )
        self.enterContext(
            patch.object(handlers, "get_manager", return_value=self.manager)
        )
        self.server = uuid4()
        self.remote = uuid4()
        self.ports = iter(range(35000, 35010))

    def connect(self, nick, *, remote=False):
        config = CONFIG.servers["Chat"].model_copy(
            update={"server_id": self.remote if remote else self.server}
        )
        handler = Mock(client_address=("127.0.0.1", next(self.ports)))
        conn = TcpConnection(handler, ServerParams(config, Client, LogWriter(Mock())))
        conn.on_connected()
        if nick:
            self.replay(conn, f"USER user{nick} 127.0.0.1 unispy.net :Test")
            self.assertIn(f" 001 {nick} ", self.replay(conn, f"NICK {nick}"))
        return conn

    @staticmethod
    def replay(conn, command):
        send = conn.handler.request.sendall
        send.reset_mock()
        conn.on_received((command + "\r\n").encode())
        return b"".join(call.args[0] for call in send.call_args_list).decode()

    def join(self, conn, room):
        result = self.replay(conn, f"JOIN {room}")
        self.assertIn(" JOIN ", result)
        self.assertIn(" 366 ", result)

    def test_normalized_modes_and_atomic_updates(self):
        owner = self.connect("Owner")
        guest = self.connect("Guest")
        self.join(owner, "#room")
        self.join(guest, "#room")
        self.replay(owner, "MODE #room +ikl-o secret 3 Guest")
        room = self.db.get(ChatChannelCaches, "#room")
        assert room
        self.assertEqual(
            room.channel_modes,
            ["no_external_messages", "operator_only_topic", "invite_only"],
        )
        self.assertEqual((room.password, room.max_num_user), ("secret", 3))
        response = self.replay(owner, "MODE #room")
        self.assertIn(" 324 * #room +ntikl 3", response)
        self.assertNotIn("secret", response)
        self.assertIn(" 482 ", self.replay(guest, "MODE #room +p"))
        self.assertIn(" 441 ", self.replay(owner, "MODE #room +po Missing"))
        self.db.refresh(room)
        self.assertNotIn("private", room.channel_modes)
        self.replay(owner, "MODE #room +o-v Guest Guest")
        member = (
            self.db.query(ChatChannelUserCaches).filter_by(display_name="Guest").one()
        )
        self.assertEqual(member.role, "operator")
        self.assertEqual(member.member_modes, [])
        self.assertIn("@Guest", self.replay(owner, "NAMES #room"))
        self.assertIn("Guest H@", self.replay(owner, "WHO #room"))

    def test_admission(self):
        owner = self.connect("Owner")
        visitor = self.connect("Visitor")
        self.join(owner, "#room")
        for mode, value, error in [
            ("k", "key", 475),
            ("l", "1", 471),
            ("b", "Vis*!*@*", 474),
            ("i", "", 473),
        ]:
            self.replay(owner, f"MODE #room +{mode} {value}")
            self.assertIn(
                f" {error} Visitor #room ", self.replay(visitor, "JOIN #room")
            )
            arg = value if mode == "b" else ""
            self.replay(owner, f"MODE #room -{mode} {arg}")
        self.replay(owner, "MODE #room +k key")
        self.assertIn(" 475 ", self.replay(visitor, "JOIN #room wrong"))
        self.assertIn(" 366 ", self.replay(visitor, "JOIN #room key"))

    def test_channel_limit_and_single_use_invite(self):
        owner = self.connect("Owner")
        visitor = self.connect("Guest")
        self.join(owner, "#room")
        self.replay(owner, "MODE #room +i")
        self.replay(owner, "INVITE Guest #room")
        self.join(visitor, "#room")
        self.replay(visitor, "PART #room")
        self.assertIn(" 473 ", self.replay(visitor, "JOIN #room"))
        for index in range(63):
            self.join(owner, f"#test{index}")
        self.assertIn(" 405 Owner #overflow ", self.replay(owner, "JOIN #overflow"))
        self.assertIsNone(self.db.get(ChatChannelCaches, "#overflow"))

    def test_operator_policies(self):

        from backends.library.database.pg_orm import Profiles, SubProfiles, Users
        from backends.protocols.gamespy.chat.policy import Policies

        rules = Policies()
        for module in ("control", "helper", "data"):
            self.enterContext(
                patch("backends.protocols.gamespy.chat." + module + ".policies", rules)
            )
        user = Users(email="chat-admin@example.test", password="test")
        self.db.add(user)
        self.db.flush()
        profile = Profiles(user_id=user.id, nick="TestOperator")
        self.db.add(profile)
        self.db.flush()
        sub = SubProfiles(
            profile_id=profile.id, unique_nick="TestOperator", namespace_id=0
        )
        self.db.add(sub)
        self.db.flush()
        owner = self.connect("Owner")
        visitor = self.connect("Visitor")
        oper = "OPER TestOperator chat-admin@example.test test"
        with patch.dict(runtime_options, UNISPY_CHAT_OPERATOR_IDS=str(profile.id)):
            self.assertIn("Authentication failed", self.replay(owner, oper))
        self.enterContext(
            patch.object(CONFIG.gamespy.chat, "operator_ids", str(profile.id))
        )
        self.assertIn(" 381 ", self.replay(owner, oper))
        self.join(owner, "#room")
        self.assertIn(r"\id\1", self.replay(owner, r"SETCHANPROPS #r* \limit\1"))
        self.assertIn(r"\limit\1", self.replay(owner, "LISTCHANPROPS *"))
        self.assertIn(" 471 ", self.replay(visitor, "JOIN #room"))
        self.replay(owner, "DELCHANPROPS 1")
        self.assertIn(
            r"\id\2", self.replay(owner, r"SETUSERMODE #room \hostmask\Vis*!*@*\mode\b")
        )
        self.assertIn("LISTUSERMODE ", self.replay(owner, "LISTUSERMODES *"))
        self.assertIn(" 474 ", self.replay(visitor, "JOIN #room"))
        self.assertIn("Usermode deleted", self.replay(owner, "DELUSERMODE 2"))
        self.join(visitor, "#room")
        self.replay(owner, "KILL Visitor :test")
        visitor.handler.request.close.assert_called_once()
        assert isinstance(owner._client, Client)
        owner._client.info.login_profile_id = profile.id
        self.replay(owner, "REGISTERNICK 0 Changed")
        self.db.refresh(sub)
        self.assertEqual(sub.unique_nick, "Changed")

    def test_control(self):
        owner = self.connect("Owner")
        self.join(owner, "#room")
        self.assertIn(" 251 Owner ", self.replay(owner, "LUSERS"))
        self.assertIn(" 302 Owner ", self.replay(owner, "USERHOST Owner"))
        self.assertEqual("", self.replay(owner, "PONG :test"))
        self.assertIn(" 451 ", self.replay(owner, "REGISTERNICK 0 test"))
        self.assertIn("Authentication failed", self.replay(owner, "OPER bad bad bad"))
        self.replay(owner, "SETGROUP #room blue")
        room = self.db.get(ChatChannelCaches, "#room")
        assert room
        self.assertEqual(room.key_values["groupname"], "blue")
        for cmd in (
            "KILL Nick :test",
            "SETCHANPROPS #room test",
            "SETUSERMODE #room test",
            "DELCHANPROPS 1",
            "DELUSERMODE 1",
            "LISTUSERMODES *",
            "LISTCHANPROPS *",
        ):
            self.assertIn(" 481 ", self.replay(owner, cmd))

    def test_list_visibility_limits_masks_and_keys(self):
        self.assertIn(" 451 ", self.replay(self.connect(None), "LIST"))
        owner = self.connect("Owner")
        visitor = self.connect("Visitor")
        for name in ("#hidden", "#r_1", "#rX1", "#private"):
            self.join(owner, name)
        self.join(visitor, "#r_1")
        for room, mode in (("#hidden", "s"), ("#private", "p")):
            self.replay(owner, f"MODE {room} +{mode}")
        self.assertIn(" 482 ", self.replay(visitor, "MODE #r_1 +s"))
        public = self.db.get(ChatChannelCaches, "#r_1")
        assert public
        public.topic = "Test lobby"
        public.password = "never-on-wire"
        public.key_values = {"region": "EU"}
        public.room_name = "GroupAlpha"
        self.db.flush()
        start = ":unispy.net 321 Visitor Channel :Users Name\r\n"
        end = ":unispy.net 323 Visitor :End of /LIST\r\n"
        row = ":unispy.net 322 Visitor #r_1 2 :Test lobby\r\n"
        self.assertEqual(self.replay(visitor, "LIST #R_?"), start + row + end)
        self.assertEqual(self.replay(visitor, "LIST group*"), start + row + end)
        self.assertEqual(self.replay(visitor, "LISTLIMIT 0"), start + end)
        self.assertEqual(self.replay(visitor, "LIST #none"), start + end)
        listing = self.replay(visitor, "LIST")
        self.assertIn(row, listing)
        self.assertEqual(listing.count(" 322 "), 2)
        self.assertNotIn("#private", listing)
        self.assertNotIn("#hidden", listing)
        self.assertEqual(self.replay(owner, "LIST *").count(" 322 "), 4)
        limited = self.replay(visitor, "LISTLIMIT 1 #r*")
        self.assertEqual(limited.count(" 322 "), 1)
        self.assertIn(listing.splitlines()[1], limited)
        keys = self.replay(visitor, "LIST #r_1 k")
        self.assertIn(r":\topic\Test lobby\limit\100\key\1\region\EU", keys)
        self.assertNotIn(public.password, keys)
        self.replay(owner, "MODE #private -p")
        self.assertIn("#private", self.replay(visitor, "LIST"))

    def test_operator_required_then_notify_local_peers(self):
        owner = self.connect("Owner")
        target = self.connect("Target")
        observer = self.connect("Observer")
        outsider = self.connect("Outsider")
        for conn in (owner, target, observer):
            self.join(conn, "#room")
        self.join(target, "#other")
        self.broker.reset_mock()
        for conn in (target, outsider):
            self.assertIn(" 482 ", self.replay(conn, "KICK #room Owner"))
        self.assertIn(" 461 * KICK ", self.replay(owner, "KICK #room"))
        self.assertIn(
            " 441 Owner Missing #room ", self.replay(owner, "KICK #room Missing")
        )
        self.assertIn(" 403 ", self.replay(owner, "KICK #missing Target"))
        self.assertEqual(
            self.db.query(ChatChannelUserCaches)
            .filter_by(channel_name="#room")
            .count(),
            3,
        )
        for conn in (target, observer, outsider):
            conn.handler.request.sendall.reset_mock()
        reply = self.replay(owner, "KICK #room target :Off topic")
        self.assertEqual(
            reply, ":Owner!userOwner@unispy.net KICK #room Target :Off topic\r\n"
        )
        for conn in (observer, target):
            conn.handler.request.sendall.assert_called_once_with(reply.encode())
        outsider.handler.request.sendall.assert_not_called()
        self.broker.publish_message.assert_not_called()
        assert isinstance(target._client, Client)
        self.assertEqual(target._client.info.joined_channels, ["#other"])
        self.assertNotIn(target.ip_endpoint, Client.channel_pool["#room"])
        self.assertIn(" #room 2 :", self.replay(observer, "LIST #room"))
        self.assertIn(" 482 ", self.replay(target, "KICK #room Owner"))
        self.join(target, "#room")

    def test_operator_grant_and_revocation(self):
        owner = self.connect("Owner")
        deputy = self.connect("Deputy")
        guest = self.connect("Guest")
        for peer in (owner, deputy, guest):
            self.join(peer, "#room")
        self.assertIn(" 482 ", self.replay(deputy, "MODE #room +o Deputy"))
        self.replay(owner, "MODE #room +o Deputy")
        self.assertIn(" KICK #room Guest ", self.replay(deputy, "KICK #room Guest"))
        self.replay(owner, "MODE #room -o Deputy")
        self.assertIn(" 482 ", self.replay(deputy, "KICK #room Owner"))

    def test_remote_target_is_notified_after_removal(self):
        owner = self.connect("Owner")
        remote = self.connect("Guest", remote=True)
        self.join(owner, "#room")
        self.join(remote, "#room")
        remote.handler.request.sendall.reset_mock()
        self.broker.reset_mock()
        reply = self.replay(owner, "KICK #room Guest")
        self.assertIn(" KICK #room Guest :Kicked", reply)
        self.assertEqual(
            self.db.query(ChatChannelUserCaches)
            .filter_by(channel_name="#room")
            .count(),
            1,
        )
        self.broker.publish_message.assert_called_once()
        event_json = self.broker.publish_message.call_args.args[0]
        event = chat_event.validate_json(event_json)
        self.assertIsInstance(event, KickNotification)
        handlers.MessageBroadcastHandler.handler_global_message(event_json)
        self.manager.broadcast.assert_called_once_with(event, [str(self.remote)])
        Client.websocket_message_callback(event_json)
        remote.handler.request.sendall.assert_called_once_with(reply.encode())
        owner.handler.request.sendall.assert_called_once_with(reply.encode())
        assert isinstance(remote._client, Client)
        self.assertNotIn("#room", remote._client.info.joined_channels)
        # A regular client broadcast must never be interpreted as a membership change.
        self.assertEqual(
            self.http.post(
                "/GameSpy/Chat/MessageBroadcast",
                json=dict(
                    info=dict(
                        server_id=str(self.server),
                        client_ip="127.0.0.1",
                        client_port=1000,
                    ),
                    data=event.model_dump(mode="json"),
                ),
            ).status_code,
            400,
        )

    def test_three_clients_channel_delivery(self):
        alice, bob, eve = (self.connect(nick) for nick in ("Alice", "Bob", "Eve"))
        clients = (alice, bob, eve)

        def exchange(sender, command, expected, recipients):
            self.broker.reset_mock()
            for conn in clients:
                conn.handler.request.sendall.reset_mock()
            self.replay(sender, command)
            self.broker.publish_message.assert_called_once()
            # Deliver after JOIN/PART has updated local membership.
            event = self.broker.publish_message.call_args.args[0]
            Client.websocket_message_callback(event)
            for conn in clients:
                output = (
                    b"".join(
                        call.args[0]
                        for call in conn.handler.request.sendall.call_args_list
                    )
                    .decode()
                    .splitlines()
                )
                lines = [
                    line
                    for line in output
                    if " 353 " not in line and " 366 " not in line
                ]
                self.assertEqual(
                    lines, [expected] if conn in recipients else [], command
                )

        exchange(alice, "JOIN #room", ":Alice!userAlice@unispy.net JOIN #room", [alice])
        exchange(bob, "JOIN #room", ":Bob!userBob@unispy.net JOIN #room", [alice, bob])
        exchange(
            alice,
            "PRIVMSG #room :hello",
            ":Alice!userAlice@unispy.net PRIVMSG #room :hello",
            [bob],
        )
        exchange(eve, "JOIN #room", ":Eve!userEve@unispy.net JOIN #room", clients)
        for sender, nick in zip(clients, ("Alice", "Bob", "Eve"), strict=True):
            exchange(
                sender,
                f"PRIVMSG #room :from {nick}",
                f":{nick}!user{nick}@unispy.net PRIVMSG #room :from {nick}",
                [c for c in clients if c is not sender],
            )
        exchange(
            bob,
            "NOTICE #room :news",
            ":Bob!userBob@unispy.net NOTICE #room :news",
            [alice, eve],
        )
        exchange(
            eve, "PART #room :bye", ":Eve!userEve@unispy.net PART #room :bye", clients
        )
        exchange(
            bob,
            "PRIVMSG #room :after",
            ":Bob!userBob@unispy.net PRIVMSG #room :after",
            [alice],
        )

        exchange(
            bob,
            "PART #room :bye",
            ":Bob!userBob@unispy.net PART #room :bye",
            [alice, bob],
        )
        exchange(
            alice,
            "PART #room :last",
            ":Alice!userAlice@unispy.net PART #room :last",
            [alice],
        )
        self.assertNotIn("#room", Client.channel_pool)

    def test_channel_exclusion_is_scoped_to_sending_server(self):
        peer = self.connect("Peer", remote=True)
        self.join(peer, "#room")
        event = chat_event.validate_json(self.broker.publish_message.call_args.args[0])
        event.sender_server_id = self.server
        send = peer.handler.request.sendall
        send.reset_mock()
        Client.websocket_message_callback(event.model_dump_json())
        send.assert_called_once_with(b":Peer!userPeer@unispy.net JOIN #room\r\n")

    def test_direct_messages_only_reach_the_encrypted_target(self):
        sender = self.connect("Alice")
        bot = self.connect("Bot", remote=True)
        observer = self.connect("Observer", remote=True)
        for conn in (bot, observer):
            conn.handler.request.sendall.reset_mock()
        assert isinstance(bot._client, Client)
        bot._client.crypto = ChatCrypt("sample")
        self.assertEqual(self.replay(sender, r"PRIVMSG Bot :\WIDEN"), "")
        self.broker.publish_message.assert_called_once()
        event_json = self.broker.publish_message.call_args.args[0]
        event = chat_event.validate_json(event_json)
        assert isinstance(event, PrivateNotification)
        handlers.MessageBroadcastHandler.handler_global_message(event_json)
        self.manager.broadcast.assert_called_once_with(event, [str(self.remote)])
        Client.websocket_message_callback(event_json)
        wire = bot.handler.request.sendall.call_args.args[0]
        self.assertEqual(
            ChatCrypt("sample").decrypt(wire),
            b":Alice!userAlice@unispy.net PRIVMSG Bot :\\WIDEN\r\n",
        )
        observer.handler.request.sendall.assert_not_called()
        # A late event cannot reach a connection with a different nickname.
        bot._client.info.nick_name = "NewNick"
        Client.websocket_message_callback(event_json)
        bot.handler.request.sendall.assert_called_once()

    def test_quit_announces_every_room_before_removing_membership(self):
        alice = self.connect("Alice")
        bot = self.connect("Bot")
        for channel in ("#room", "#other"):
            self.join(bot, channel)
            self.join(alice, channel)
        self.broker.reset_mock()
        self.assertNotIn(" PART ", self.replay(alice, "QUIT :gone"))
        self.assertEqual(self.broker.publish_message.call_count, 2)
        self.assertFalse(
            self.db.query(ChatChannelUserCaches).filter_by(nick_name="Alice").count()
        )
