"""Wire regression tests for GP, chat, NAT negotiation and statistics."""

import unittest
from unittest.mock import Mock

from core.contracts.presence_search_player.directory import DirectoryResult, Match
from frontends.gamespy.protocols.chat.contracts.requests import (
    GetUdpRelayRequest,
    InviteRequest,
    LoginPreAuthRequest,
)
from frontends.gamespy.protocols.game_status.contracts.requests import (
    NewGameRequest,
    UpdateGameRequest,
)
from frontends.gamespy.protocols.nat_negotiation.abstractions.contracts import (
    MAGIC_DATA,
)
from frontends.gamespy.protocols.nat_negotiation.applications.preinit import Pending
from frontends.gamespy.protocols.presence_connection_manager.contracts.requests import (
    SocialRequest,
)
from frontends.gamespy.protocols.presence_search_player.contracts.responses import (
    PMatchResponse,
    ProfileListResponse,
)


class GameSpyWireTests(unittest.TestCase):
    def test_preinit_pair_and_expiry(self):
        state = Pending()
        first, second = Mock(), Mock()
        first.connection.remote_ip = "127.0.0.1"
        second.connection.remote_ip = "127.0.0.2"
        header = MAGIC_DATA + b"\x03\x0f\x00\x00\x00\x08"
        left = header + b"\x00\x00\x01\x00\x00\x00"
        right = header + b"\x01\x00\x02\x00\x00\x00"
        self.assertFalse(state.receive(left[:-1], first, 0))
        self.assertEqual(state.receive(left, first, 0)[0][1][13], 0)
        same = right[:14] + left[14:]
        self.assertEqual(state.receive(same, second, 1)[0][1][13], 1)
        ready = state.receive(right, second, 2)
        self.assertEqual(len(ready), 2)
        for client, ack in ready:
            source = left if client is first else right
            self.assertEqual(
                ack, source[:7] + b"\x10" + source[8:13] + b"\x02" + source[14:]
            )
        self.assertEqual(state.receive(right, second, 34)[0][1][13], 0)

    def test_directory(self):
        response = ProfileListResponse(DirectoryResult(buddies=[2, 8]))
        response.build()
        self.assertEqual(
            response.sending_buffer,
            "\\profilelist\\\\count\\2\\o\\2\\o\\8\\pldone\\final\\",
        )
        hidden = ProfileListResponse(DirectoryResult(hidden=True))
        hidden.build()
        self.assertEqual(hidden.sending_buffer, "\\profilelist\\\\hidden\\1\\final\\")
        pm = PMatchResponse(
            DirectoryResult(
                matches=[Match(profile_id=7, nick="Test", status="Playing", code=2)]
            )
        )
        pm.build()
        self.assertEqual(
            pm.sending_buffer,
            "\\psr\\7\\nick\\Test\\status\\Playing\\statuscode\\2\\psrdone\\final\\",
        )

    def test_social_commands(self):
        for name in (
            "bm",
            "updateui",
            "updatepro",
            "statusinfo",
            "delbuddy",
            "inviteto",
            "pinvite",
        ):
            req = SocialRequest.gs_parse(f"\\{name}\\1\\id\\5\\final\\")
            self.assertEqual(req.command_name.value, name)
            self.assertEqual(req.operation_id, 5)

    def test_chat(self):
        invite = InviteRequest.gs_parse("INVITE test :#room")
        self.assertEqual((invite.nick_name, invite.channel_name), ("test", "#room"))
        self.assertEqual(
            GetUdpRelayRequest.gs_parse("GETUDPRELAY #room").channel_name, "#room"
        )
        self.assertEqual(
            LoginPreAuthRequest.gs_parse("LOGINPREAUTH abc challenge").auth_token, "abc"
        )

    def test_game_frames(self):
        start = NewGameRequest.gs_parse("\\newgame\\\\sesskey\\123\\connid\\4\\final\\")
        update = UpdateGameRequest.gs_parse(
            "\\updgame\\\\sesskey\\123\\done\\1\\gamedata\\score\x011\\final\\"
        )
        self.assertEqual(start.session_key, update.session_key)
        self.assertIsNone(update.connection_id)
        self.assertTrue(update.is_done)
        self.assertEqual(update.game_data, "score\x011")

    def test_social_reply_fields(self):
        from frontends.gamespy.protocols.presence_connection_manager.contracts.responses import (
            DeleteProfileResponse,
            SocialErrorResponse,
            SocialNotificationResponse,
        )
        from frontends.gamespy.protocols.presence_connection_manager.contracts.results import (
            DeleteProfileResult,
            SocialNotificationResult,
            SocialResult,
        )

        message = SocialNotificationResult(
            operation_id=5,
            sender_id=7,
            timestamp=100,
            kind=1,
            message="hello",
            status={},
        )
        for reply, expected in (
            (
                SocialNotificationResponse(message),
                "\\bm\\1\\f\\7\\date\\100\\msg\\hello\\final\\",
            ),
            (
                SocialNotificationResponse(
                    message.model_copy(update={"status": {"state": "2"}})
                ),
                "\\bsi\\\\profile\\7\\state\\2\\final\\",
            ),
            (
                SocialErrorResponse(SocialResult(operation_id=5, error=4)),
                "\\error\\\\err\\4\\id\\5\\final\\",
            ),
            (
                DeleteProfileResponse(
                    DeleteProfileResult(operation_id=0, reply_id="1")
                ),
                "\\dpr\\1\\id\\1\\final\\",
            ),
        ):
            reply.build()
            self.assertEqual(reply.sending_buffer, expected)

    def test_update_user_info_excludes_cleartext(self):
        request = SocialRequest.gs_parse(
            "\\updateui\\1\\password\\sample\\id\\5\\final\\"
        )
        self.assertTrue(request.password_hash)
        self.assertNotIn("sample", request.model_dump_json())
