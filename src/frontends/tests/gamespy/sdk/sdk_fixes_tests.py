"""Replay packets from the eight-byte GP, SOAP and default socket SDK run."""

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from backends.library.database.pg_orm import InitPacketCaches
from backends.protocols.gamespy.natneg.helpers import NatProtocolHelper
from core.contracts.natneg.enums import ConnectPacketStatus
from frontends.gamespy.library.extentions.password_encoder import decode, encode
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.natneg.contracts.requests import (
    InitRequest,
    ReportRequest,
)
from frontends.gamespy.protocols.natneg.contracts.responses import ConnectResponse
from frontends.gamespy.protocols.natneg.contracts.results import ConnectResult
from frontends.gamespy.protocols.presence_connection_manager.contracts import (
    requests as gp,
)
from frontends.gamespy.protocols.presence_connection_manager.contracts import (
    responses as gr,
)
from frontends.gamespy.protocols.presence_connection_manager.contracts import (
    results as g,
)
from frontends.gamespy.protocols.presence_search_player.contracts import (
    requests as search,
)
from frontends.gamespy.protocols.presence_search_player.contracts import responses as sr
from frontends.gamespy.protocols.presence_search_player.contracts import results as s
from frontends.gamespy.protocols.web_services.modules.auth.abstractions import (
    contracts as auth,
)
from frontends.gamespy.protocols.web_services.modules.auth.aggregates.exceptions import (
    InvalidPasswordException,
)
from frontends.gamespy.protocols.web_services.modules.auth.contracts.requests import (
    LoginProfileRequest,
)
from frontends.gamespy.protocols.web_services.modules.auth.contracts.responses import (
    LoginProfileResponse,
)
from frontends.gamespy.protocols.web_services.modules.auth.contracts.results import (
    LoginProfileResult,
)

PACKETS = json.loads(Path(__file__).with_name("sdk_fix_packets.json").read_text())


class SDKFixTests(unittest.TestCase):
    def test_gp_encoding(self):
        self.assertEqual(encode("test1234"), "YpeHhhrp35g_")
        self.assertEqual(decode("YpeHhhrp35g_"), "test1234")
        for length in range(1, 33):
            self.assertEqual(decode(encode("a" * length)), "a" * length)

    def test_gp_account(self):
        packet = PACKETS["NewUser"]
        registration = search.NewUserRequest.gs_parse(packet["request"])
        response = sr.NewUserResponse(s.NewUserResult(**packet["result"]))
        response.build()
        self.assertEqual(response.sending_buffer, packet["response"])
        packet = PACKETS["Login"]
        request = gp.LoginRequest.gs_parse(packet["request"])
        result = dict(packet["result"])
        self.assertEqual(request.user_challenge, result["user_challenge"])
        result["data"] = dict(result["data"], password_hash=registration.password)
        response = gr.LoginResponse(g.LoginResult(**result))
        response.build()
        self.assertEqual(response.sending_buffer, packet["response"])

    def test_web_auth(self):
        packet = PACKETS["Web"]
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        cipher = key.public_key().encrypt(b"test1234", padding.PKCS1v15()).hex()
        raw = HttpData(**packet["request"])
        raw.body = raw.body.replace("{cipher}", cipher)
        with patch.object(auth, "_key_bytes", return_value=pem):
            request = LoginProfileRequest.gs_parse(raw)
            self.assertIsNone(request.cdkey)
            self.assertEqual(
                request.password,
                search.NewUserRequest.gs_parse(PACKETS["NewUser"]["request"]).password,
            )
            response = LoginProfileResponse(
                LoginProfileResult(**packet["result"], session_token="fixture")
            )
            response.build()
        body = response.sending_buffer.body
        cert = ET.fromstring(body).find("certificate")
        assert cert is not None
        signature = cert.findtext("signature")
        assert signature is not None
        self.assertEqual(
            body,
            packet["response"].format(
                expiretime=response._expiretime,
                signature=signature,
                peerkeyprivate=response._peer_private,
                peerkeymodulus=response._peer_modulus,
                serverdata=response._server_data,
            ),
        )
        key.public_key().verify(
            bytes.fromhex(signature),
            getattr(response, "_LoginResponseBase__compute_hash")(),
            padding.PKCS1v15(),
            hashes.MD5(),
        )

    def test_web_denial(self):
        packet = PACKETS["Web"]
        error = InvalidPasswordException(
            "Invalid credentials", packet["result"]["command_name"]
        )
        error.build()
        self.assertEqual(error.sending_buffer.body, packet["denied"])
        self.assertNotIn("SessionToken", error.sending_buffer.headers or {})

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
        from backends.protocols.gamespy.natneg import data
        from backends.protocols.gamespy.natneg.handlers import ReportHandler
        from frontends.gamespy.protocols.natneg.aggregates.enums import NatPortType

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
