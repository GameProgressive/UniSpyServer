import unittest

import responses

from frontends.gamespy.protocols.game_status.aggregations.enums import (
    PersistStorageType,
)
from frontends.gamespy.protocols.game_status.aggregations.gscrypt import GSCrypt
from frontends.gamespy.protocols.game_status.applications.handlers import (
    AuthPlayerHandler,
    SetPlayerDataHandler,
    UpdateGameHandler,
)
from frontends.gamespy.protocols.game_status.contracts.requests import (
    AuthGameRequest,
    AuthPlayerRequest,
    GetPlayerDataRequest,
    GetProfileIdRequest,
    NewGameRequest,
    SetPlayerDataRequest,
    UpdateGameRequest,
)
from frontends.tests.gamespy.game_status.mock_objects import create_client


class HandlerTests(unittest.TestCase):
    @responses.activate
    def test_set_player_data_20230329(self):
        client = create_client()
        raw = "\\setpd\\\\pid\\1\\ptype\\1\\dindex\\0\\kv\\1\\lid\\2\\length\\111\\data\\|title||victories|0|timestamp|37155|league|Team17|winner||crc|-1|player_0|spyguy|ip_0||pid_0|0|auth_0|[00]\\final\\"
        request = SetPlayerDataRequest.gs_parse(raw)
        self.assertEqual(1, request.profile_id)
        self.assertEqual(PersistStorageType.PRIVATE_READ_WRITE, request.storage_type)
        self.assertEqual(0, request.data_index)
        self.assertEqual(111, request.length)
        self.assertEqual(
            "|title||victories|0|timestamp|37155|league|Team17|winner||crc|-1|player_0|spyguy|ip_0||pid_0|0|auth_0|[00]",
            request.game_data,
        )

        handler = SetPlayerDataHandler(client, request)
        handler.handle()

    @responses.activate
    def test_gamespysdk_update_game_20230329(self):
        raw1 = "\\updgame\\\\sesskey\\20298203\\connid\\0\\done\\0\\gamedata\\\u0001hostname\u0001My l33t Server\u0001mapname\u0001Level 33\u0001gametype\u0001hunter\u0001gamever\u00011.230000\u0001player_0\u0001Bob!\u0001points_0\u00014\u0001deaths_0\u00012\u0001pid_0\u000132432423\u0001auth_0\u00017cca8e60a13781eebc820a50754f57cd\u0001player_1\u0001Joey\u0001points_1\u00012\u0001deaths_1\u00014\u0001pid_1\u0001643423\u0001auth_1\u000119ea14d9d92a7fcc635cf5716944d9bc\\final\\"
        raw2 = "\\updgame\\\\sesskey\\20298203\\connid\\0\\done\\1\\gamedata\\\u0001hostname\u0001My l33t Server\u0001mapname\u0001Level 33\u0001gametype\u0001hunter\u0001gamever\u00011.230000\u0001player_0\u0001Bob!\u0001points_0\u00016\u0001deaths_0\u00013\u0001pid_0\u000132432423\u0001auth_0\u00017cca8e60a13781eebc820a50754f57cd\u0001player_1\u0001Joey\u0001points_1\u00013\u0001deaths_1\u00016\u0001pid_1\u0001643423\u0001auth_1\u000119ea14d9d92a7fcc635cf5716944d9bc\\final\\"
        client = create_client()
        client.on_received(
            b"\\auth\\\\gamename\\gmtest\\response\\mock\\id\\1\\final\\"
        )
        self.assertTrue(client.info.is_game_authenticated)
        request = UpdateGameRequest.gs_parse(raw1)
        handler = UpdateGameHandler(client, request)
        handler.handle()
        self.assertEqual("20298203", request.session_key)
        self.assertEqual(0, request.connection_id)
        self.assertEqual(False, request.is_done)
        self.assertEqual(
            "\u0001hostname\u0001My l33t Server\u0001mapname\u0001Level 33\u0001gametype\u0001hunter\u0001gamever\u00011.230000\u0001player_0\u0001Bob!\u0001points_0\u00014\u0001deaths_0\u00012\u0001pid_0\u000132432423\u0001auth_0\u00017cca8e60a13781eebc820a50754f57cd\u0001player_1\u0001Joey\u0001points_1\u00012\u0001deaths_1\u00014\u0001pid_1\u0001643423\u0001auth_1\u000119ea14d9d92a7fcc635cf5716944d9bc",
            request.game_data,
        )
        request = UpdateGameRequest.gs_parse(raw2)
        handler = UpdateGameHandler(client, request)
        handler.handle()

    @responses.activate
    def test_worm3d_auth_player(self):
        # Encode the Worms 3D authp capture from game_tests with the SDK wire key.
        raw = (
            bytes.fromhex(
                "1b0018113b00256f342e0531540f021c40341b560f53654541567d7e0759516b43410b222504090130494a057173045b013744255f2d233d5f"
            )
            + b"\\final\\"
        )
        plaintext = GSCrypt().decrypt(raw).decode()
        request = AuthPlayerRequest.gs_parse(plaintext)
        self.assertEqual(1, request.profile_id)
        self.assertEqual(2, request.local_id)
        self.assertEqual("7b6658e99f448388fbeddc93654e6dd4", request.response)
        client = create_client()
        handler = AuthPlayerHandler(client, request)
        handler.handle()

    @responses.activate
    def test_auth(self):
        raw = "\\auth\\\\gamename\\crysis2\\response\\xxxxx\\port\\30\\id\\1\\final\\"
        request = AuthGameRequest.gs_parse(raw)
        self.assertEqual("crysis2", request.game_name)
        self.assertEqual(30, request.port)
        self.assertEqual(1, request.local_id)

    @responses.activate
    def test_get_player_data(self):
        raw = (
            "\\getpd\\\\pid\\0\\ptype\\0\\dindex\\1\\keys\\hello\x01hi\\lid\\1\\final\\"
        )

        request = GetPlayerDataRequest.gs_parse(raw)
        self.assertEqual(0, request.profile_id)
        self.assertEqual(PersistStorageType.PRIVATE_READ_ONLY, request.storage_type)
        self.assertEqual(1, request.data_index)
        self.assertEqual(2, len(request.keys))
        self.assertEqual("hello", request.keys[0])
        self.assertEqual("hi", request.keys[1])

    @responses.activate
    def test_get_profile_id(self):
        raw = "\\getpid\\\\nick\\xiaojiuwo\\keyhash\\00000\\lid\\1\\final\\"
        request = GetProfileIdRequest.gs_parse(raw)
        self.assertEqual("xiaojiuwo", request.nick)
        self.assertEqual("00000", request.key_hash)
        self.assertEqual(1, request.local_id)

    @responses.activate
    def test_new_game(self):
        raw1 = "\\newgame\\\\connid\\123\\sesskey\\123456\\lid\\1\\final\\"
        request1 = NewGameRequest.gs_parse(raw1)
        self.assertEqual(123, request1.connection_id)
        self.assertEqual("123456", request1.session_key)
        self.assertEqual(1, request1.local_id)

        raw2 = "\\newgame\\\\connid\\123\\sesskey\\123456\\challenge\\123456789\\lid\\1\\final\\"
        request2 = NewGameRequest.gs_parse(raw2)
        self.assertEqual(123, request2.connection_id)
        self.assertEqual("123456", request2.session_key)
        self.assertEqual("123456789", request2.challenge)
        self.assertEqual(1, request2.local_id)

    @responses.activate
    def test_update_game(self):
        raw1 = "\\updgame\\\\sesskey\\0\\done\\1\\gamedata\\hello\\lid\\1\\final\\"
        request1 = UpdateGameRequest.gs_parse(raw1)
        self.assertEqual("0", request1.session_key)
        self.assertEqual(True, request1.is_done)
        self.assertEqual("hello", request1.game_data)
        self.assertEqual(None, request1.connection_id)
        raw2 = "\\updgame\\\\sesskey\\0\\connid\\1\\done\\1\\gamedata\\hello\\lid\\1\\final\\"
        request2 = UpdateGameRequest.gs_parse(raw2)
        self.assertEqual("0", request2.session_key)
        self.assertEqual(True, request2.is_done)
        self.assertEqual("hello", request2.game_data)
        self.assertEqual(1, request2.connection_id)

    @responses.activate
    def test_auth_player_2025_11_06(self):
        raw = "\\authp\\\\nick\\spyguy\\keyhash\\00000a308fd86a7eb92cbc8322b03a36\\resp\\a146083990caca4925e3144deb552817\\lid\\1\\final\\"
        request = AuthPlayerRequest.gs_parse(raw)
        client = create_client()
        handler = AuthPlayerHandler(client, request)
        handler.handle()


if __name__ == "__main__":
    unittest.main()
