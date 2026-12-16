import unittest
from unittest.mock import Mock

from backends.services.chat.service import Admission, ChatService, JoinDenied, Recipient


class ChatServiceTests(unittest.TestCase):
    def test_neutral_modes(self):
        from backends.services.chat.modes import ChannelPolicy, MemberPolicy
        from core.contracts.chat.enums import (
            ChannelMemberMode,
            ChannelMemberRole,
            ChannelMode,
        )
        from core.contracts.chat.modes import ChannelModeCommand

        command = ChannelModeCommand.model_validate(
            {
                "channel_name": "lobby",
                "changes": [
                    {"operation": "add", "mode": "invite_only"},
                    {"operation": "add", "mode": "user_limit", "value": 2},
                    {"operation": "add", "mode": "voice", "value": "guest"},
                ],
            }
        )
        room = ChannelPolicy([], None, None, [])
        guest = MemberPolicy(ChannelMemberRole.MEMBER, [])
        owner = MemberPolicy(ChannelMemberRole.OWNER, [])
        with self.assertRaises(PermissionError):
            ChatService.change_modes(guest, room, command.changes, lambda _: guest)
        self.assertEqual(room.enabled, [])
        ChatService.change_modes(owner, room, command.changes, lambda _: guest)
        self.assertEqual(
            room.enabled, [ChannelMode.INVITE_ONLY, ChannelMode.USER_LIMIT]
        )
        self.assertEqual(guest.modes, [ChannelMemberMode.VOICE])
        self.assertEqual(
            ChatService.admission(room, 2, invited=True).denial(), JoinDenied.FULL
        )

    def test_reject_wire_flags_and_invalid_values(self):
        from core.contracts.chat.modes import ModeChange

        for mode, value in [
            ("i", None),
            ("user_limit", 0),
            ("user_limit", True),
            ("user_limit", "8"),
            ("operator", None),
            ("secret", "yes"),
        ]:
            with self.subTest(mode=mode, value=value), self.assertRaises(ValueError):
                ModeChange.model_validate(
                    {"mode": mode, "value": value, "operation": "add"}
                )

    def test_join_missing_channel_requires_explicit_creation(self):
        store = Mock()
        store.find.return_value = None
        self.assertIs(ChatService.join_channel(store), JoinDenied.NOT_FOUND)
        store.add.assert_not_called()
        store.rules.return_value = Admission()
        store.add.return_value = "member"
        self.assertEqual(
            ChatService.join_channel(store, create=lambda: "new"), ("new", "member")
        )
        store.add.assert_called_once_with("new")

    def test_rejected_join_does_not_write_membership(self):
        store = Mock()
        store.rules.return_value = Admission(banned=True)
        self.assertIs(ChatService.join_channel(store), JoinDenied.BANNED)
        store.add.assert_not_called()

    def test_admission(self):
        self.assertIs(
            Admission(invite_only=True, banned=True).denial(),
            JoinDenied.INVITE_REQUIRED,
        )
        self.assertIs(
            Admission(invite_only=True, invited=True, banned=True).denial(),
            JoinDenied.BANNED,
        )
        self.assertIsNone(Admission(invite_only=True, invited=True).denial())
        self.assertIs(Admission(capacity=2, occupied=2).denial(), JoinDenied.FULL)
        self.assertIsNone(Admission(capacity=2, occupied=1).denial())

    def test_kick_requires_same_channel_and_operator(self):
        for actor, target, operator, allowed in [
            ("a", "a", True, True),
            ("a", "a", False, False),
            ("b", "a", True, False),
            ("a", "b", True, False),
        ]:
            self.assertEqual(
                ChatService.can_kick(
                    channel="a",
                    actor_channel=actor,
                    target_channel=target,
                    operator=operator,
                ),
                allowed,
            )

    def test_fanout_excludes_member_before_grouping_frontends(self):
        rows = [Recipient("A", "one"), Recipient("B", "one"), Recipient("C", "two")]
        self.assertEqual(ChatService.broadcast(rows), ["one", "two"])
        self.assertEqual(ChatService.broadcast(rows, exclude="A"), ["one", "two"])
        self.assertEqual(ChatService.broadcast(rows, exclude="C"), ["one"])

    def test_whisper_is_exact_and_never_falls_back(self):
        rows = [Recipient(1, "a"), Recipient(2, "b"), Recipient(2, "b")]
        self.assertEqual(ChatService.whisper(2, rows), ["b"])
        self.assertEqual(ChatService.whisper(3, rows), [])
