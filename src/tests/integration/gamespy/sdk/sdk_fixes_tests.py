import json
import unittest
from importlib.resources import files
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backends.library.database.pg_orm import InitPacketCaches
from core.contracts.nat_negotiation.enums import ConnectPacketStatus
from frontends.gamespy.protocols.nat_negotiation.contracts.requests import (
    InitRequest,
    ReportRequest,
)
from frontends.gamespy.protocols.nat_negotiation.contracts.responses import (
    ConnectResponse,
)
from frontends.gamespy.protocols.nat_negotiation.contracts.results import ConnectResult
from frontends.gamespy.protocols.nat_negotiation.helpers import NatProtocolHelper

PACKETS = json.loads(
    files("frontends.tests.gamespy.sdk").joinpath("sdk_fix_packets.json").read_text()
)


class SDKFixTests(unittest.TestCase):
    def test_default_socket(self):
        for index in (0, 1):
            packet = PACKETS[f"NN{index}"]
            requests = [
                InitRequest.gs_parse(bytes.fromhex(x)) for x in packet["requests"]
            ]
            self.assertFalse(any(r.use_game_port for r in requests))
            # Return NN1 last, as an unordered SQL query may do.
            caches: list[InitPacketCaches] = [
                Mock(**vars(r), public_ip="127.0.0.1", public_port=packet["port"])
                for r in sorted(requests, key=lambda r: r.port_type.value, reverse=True)
            ]
            peer = NatProtocolHelper(caches)
            self.assertEqual(peer.private_port, packet["port"])
            response = ConnectResponse(
                ConnectResult(
                    is_both_client_ready=True,
                    version=peer.version,
                    cookie=peer.cookie,
                    ip=peer.private_ip,
                    port=peer.private_port,
                    status=ConnectPacketStatus.NO_ERROR,
                )
            )
            response.build()
            self.assertEqual(response.sending_buffer.hex(), packet["response"])
            report = ReportRequest.gs_parse(bytes.fromhex(packet["report"]))
            self.assertTrue(report.is_nat_success)
            self.assertEqual(report.client_index.value, index)
            self.assertEqual(report.cookie, peer.cookie)

    def test_profile_checks_password_and_bound_cdkey(self):
        from unittest.mock import Mock

        from backends.protocols.gamespy.web_services.data import authenticate_profile
        from frontends.gamespy.library.extentions.password_encoder import get_md5_hash

        digest = get_md5_hash("test1234")
        session = Mock()
        session.query().select_from().join().join().where().one_or_none.return_value = (
            SimpleNamespace(id=6, password=digest),
            SimpleNamespace(id=3, nick="sdkuser"),
            SimpleNamespace(unique_nick="sdkuser", cd_key_enc="fixture"),
        )

        def check(password, cdkey):
            return authenticate_profile(
                "sdkuser", 0, 0, "probe@example.com", password, cdkey, session
            )

        self.assertIsNone(check(digest, None))
        self.assertIsNone(check(digest, "wrong"))
        self.assertIsNone(check(get_md5_hash("negative"), "fixture"))
        self.assertIsNotNone(check(digest, "fixture"))

    def test_default_report_uses_nn1_when_gp_missing(self):
        from backends.protocols.gamespy.nat_negotiation import data
        from backends.protocols.gamespy.nat_negotiation.handlers import ReportHandler
        from frontends.gamespy.protocols.nat_negotiation.aggregates.enums import (
            NatPortType,
        )

        handler = object.__new__(ReportHandler)
        handler._session = Mock()
        report = ReportRequest.gs_parse(bytes.fromhex(PACKETS["NN0"]["report"]))
        handler._request = Mock(data=report)
        cache = SimpleNamespace(
            use_game_port=False, public_ip="127.0.0.1", private_ip="192.0.2.1"
        )
        with (
            patch.object(data, "get_init_cache", side_effect=[None, cache]) as get,
            patch.object(data, "update_nat_result_info") as save,
        ):
            handler._data_operate()
            self.assertEqual(
                [c.args[2] for c in get.call_args_list],
                [NatPortType.GP, NatPortType.NN1],
            )
            self.assertTrue(save.call_args.args[0].is_success)
