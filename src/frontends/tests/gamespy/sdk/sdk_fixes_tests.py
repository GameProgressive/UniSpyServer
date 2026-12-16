import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from frontends.gamespy.library.extentions.password_encoder import decode, encode
from frontends.gamespy.library.network.http_data import HttpData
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
