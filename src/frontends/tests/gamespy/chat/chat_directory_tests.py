from unittest import TestCase

from frontends.gamespy.protocols.chat.contracts.requests import (
    KickRequest,
    ListLimitRequest,
    ListRequest,
)


class ChatCommandTests(TestCase):
    def test_list_options_and_optional_reason(self):
        self.assertEqual(ListRequest.gs_parse("LIST ").filter, "*")
        request = ListLimitRequest.gs_parse("LISTLIMIT 3 K #Room*")
        self.assertEqual(request.max_number_of_channels, 3)
        self.assertEqual(request.filter, "#Room*")
        self.assertTrue(request.include_channel_keys)
        self.assertEqual(KickRequest.gs_parse("KICK #room B").reason, "Kicked")
        self.assertEqual(KickRequest.gs_parse("KICK #room B :a :b").reason, "a :b")
