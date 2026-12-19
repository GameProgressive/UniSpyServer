import unittest

from frontends.gamespy.protocols.query_report.v2.aggregates.enums import CommndName
from frontends.gamespy.protocols.query_report.v2.contracts.requests import (
    AvaliableRequest,
    ChallengeRequest,
    EchoRequest,
    HeartbeatRequest,
)

# Layout: packet type, four-byte instant key, optional availability prefix, game name.
AVALIABLE_REQUEST = b'\t\x00\x00\x00\x00\t\x00\x00\x00\x00gamespy\x00'

CHALLENGE_REQUEST = b'\x01\x00\x00\x00\x00gamespy\x00'

ECHO_REQUEST = b'\x02\x00\x00\x00\x00gamespy\x00'

HEARTBEAT_REQUEST = b'\x03\xae\x1fwdlocalip0\x00192.168.0.109\x00localport\x0011111\x00natneg\x001\x00statechanged\x003\x00gamename\x00gmtest\x00hostname\x00GameSpy QR2 Sample\x00gamever\x002.00\x00hostport\x0025000\x00mapname\x00gmtmap1\x00gametype\x00arena\x00numplayers\x006\x00numteams\x002\x00maxplayers\x0032\x00gamemode\x00openplaying\x00teamplay\x001\x00fraglimit\x000\x00timelimit\x0040\x00gravity\x00800\x00rankingon\x001\x00\x00\x00\x06player_\x00score_\x00deaths_\x00ping_\x00team_\x00time_\x00\x00Joe Player\x0027\x006\x00123\x001\x00409\x00L33t 0n3\x006\x0023\x00277\x000\x00673\x00Raptor\x0030\x001\x00146\x001\x00701\x00Gr81\x0021\x0016\x00125\x001\x00582\x00Flubber\x003\x0021\x00110\x000\x00298\x00Sarge\x003\x0028\x00125\x001\x00590\x00\x00\x02team_t\x00score_t\x00avgping_t\x00\x00Red\x00294\x00379\x00Blue\x0089\x00383\x00'


class RequestTest(unittest.TestCase):
    def test_available(self):
        request = AvaliableRequest.gs_parse(AVALIABLE_REQUEST)
        self.assertEqual(CommndName.AVALIABLE_CHECK, request.command_name)
        self.assertEqual("0", request.instant_key)

    def test_challenge(self):
        request = ChallengeRequest.gs_parse(CHALLENGE_REQUEST)
        self.assertEqual(CommndName.CHALLENGE, request.command_name)
        self.assertEqual("0", request.instant_key)

    def test_echo_request(self):

        request = EchoRequest.gs_parse(ECHO_REQUEST)
        self.assertEqual(CommndName.ECHO, request.command_name)
        self.assertEqual("0", request.instant_key)

    def test_heartbeat(self):

        request = HeartbeatRequest.gs_parse(HEARTBEAT_REQUEST)
        self.assertEqual("gmtest", request.game_name)
        self.assertEqual("2921297764", request.instant_key)
        assert request.game_data is not None
        self.assertEqual(61, len(request.game_data))
