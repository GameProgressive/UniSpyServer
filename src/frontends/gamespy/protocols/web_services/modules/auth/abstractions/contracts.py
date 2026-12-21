from core.settings import runtime_options
import datetime
from pathlib import Path
from typing import TYPE_CHECKING, cast

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import (
    RSAPrivateKey,
    generate_private_key,
)

import core.contracts.web_services.auth.base as shared
from core.contracts.web_services.auth.base import NAMESPACE as NAMESPACE
from core.contracts.web_services.auth.base import LoginResultBase as LoginResultBase
from core.contracts.web_services.auth.base import ResultBase as ResultBase
from core.contracts.web_services.auth.certificate import signed_data
from ..certificate import (
    server_data,
)
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions import contracts as lib
from frontends.gamespy.protocols.web_services.aggregates.soap_envelop import (
    SoapEnvelop,
)

from ..aggregates.enums import (
    AuthCode,
)

PEER_KEY_EXPONENT = "010001"
SIGNATURE_PREFIX = "0001FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF003020300C06082A864886F70D020505000410"


def _key_bytes() -> bytes:
    # The SDK must use the matching public modulus.
    return Path(runtime_options["UNISPY_AUTH_KEY"]).read_bytes()


def decrypt_rsa(cipher: str) -> str:
    private_key = serialization.load_pem_private_key(
        _key_bytes(),
        password=None,  # Set this if your key is encrypted
        backend=default_backend(),
    )
    if TYPE_CHECKING:
        private_key = cast(RSAPrivateKey, private_key)
    plaintext = private_key.decrypt(bytes.fromhex(cipher), padding.PKCS1v15())
    assert isinstance(plaintext, bytes)
    plaintext_hex = bytes.hex(plaintext)
    return plaintext_hex


def sign_rsa(plan_text: bytes) -> str:
    private_key = serialization.load_pem_private_key(
        _key_bytes(),
        password=None,  # Set this if your key is encrypted
        backend=default_backend(),
    )
    if TYPE_CHECKING:
        private_key = cast(RSAPrivateKey, private_key)
    sig = private_key.sign(plan_text, padding.PKCS1v15(), algorithm=hashes.MD5())
    assert isinstance(sig, bytes)
    sig_hex = bytes.hex(sig)
    return sig_hex


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["version"] = int(data.str_mapping["version"])
        data_dict["partner_code"] = int(data.str_mapping["partnercode"])
        data_dict["namespace_id"] = int(data.str_mapping["namespaceid"])
        data_dict["game_id"] = data.int_mapping.get("gameid")
        data = RequestBase(**data_dict)
        return data

    def _parse_password(self):
        password_dict = self.request_dict["password"]
        assert isinstance(password_dict, dict)
        enc_password = password_dict["Value"]
        password = decrypt_rsa(enc_password)
        import hashlib

        hash_obj = hashlib.sha256()
        hash_obj.update(password.encode("utf-8"))
        hash_hex = hash_obj.hexdigest()
        return hash_hex


class LoginResponseBase(lib.ResponseBase):
    _result: LoginResultBase
    _content: SoapEnvelop
    _expiretime: int

    def __init__(self, result: LoginResultBase) -> None:
        assert isinstance(result, LoginResultBase)
        super().__init__(result)
        self._expiretime = int(
            (
                datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1)
            ).timestamp()
        )

    def build(self) -> None:
        self._build_context()
        body = str(self._content)
        headers = {
            "SessionToken": self._result.session_token,
            "Content-Length": len(body),
        }
        self.sending_buffer = HttpData(path=None, headers=headers, body=body)

    def _build_context(self):
        self._content.add("responseCode", AuthCode.SUCCESS.value)
        self._content.add("certificate")
        self._content.add("length", self._result.length)
        self._content.add("version", self._result.version)
        self._content.add("partnercode", self._result.partner_code)
        self._content.add("namespaceid", self._result.namespace_id)
        self._content.add("userid", self._result.user_id)
        self._content.add("profileid", self._result.profile_id)
        self._content.add("expiretime", self._expiretime)
        self._content.add("profilenick", self._result.profile_nick)
        self._content.add("uniquenick", self._result.unique_nick)
        if self._result.cdkey_hash is not None:
            self._content.add("cdkeyhash", self._result.cdkey_hash)
        # GameSpy uses a separate 1024-bit peer key per certificate.
        peer = generate_private_key(
            public_exponent=65537, key_size=1024
        ).private_numbers()
        self._peer_modulus = f"{peer.public_numbers.n:0256X}"
        self._peer_private = f"{peer.d:0256X}"
        self._content.add("peerkeymodulus", self._peer_modulus)
        self._content.add("peerkeyexponent", PEER_KEY_EXPONENT)
        self._server_data = server_data(bytes.fromhex(self._peer_private))
        self._content.add("serverdata", self._server_data)
        hash_str = self.__compute_hash()
        # signature = ClientInfo.SIGNATURE_PREFIX + hash_str
        signature = sign_rsa(hash_str).upper()
        # sig_reverse = int.from_bytes(bytes.fromhex(signature)).to_bytes(len(bytes.fromhex(signature)),"big").hex()
        #! dotnet sdk donot verify signature
        #! c sdk verify signature
        self._content.add("signature", signature)
        self._content.go_to_content_element()
        self._content.add("peerkeyprivate", self._peer_private)
        """
        This peer private key is using for p2p key exchange, not for client to web server authentication
        """

    def __compute_hash(self) -> bytes:
        return signed_data(
            {
                "length": str(self._result.length),
                "version": str(self._result.version),
                "partnercode": str(self._result.partner_code),
                "namespaceid": str(self._result.namespace_id),
                "userid": str(self._result.user_id),
                "profileid": str(self._result.profile_id),
                "expiretime": str(self._expiretime),
                "profilenick": self._result.profile_nick,
                "uniquenick": self._result.unique_nick,
                "cdkeyhash": self._result.cdkey_hash or "",
                "peerkeymodulus": self._peer_modulus,
                "peerkeyexponent": PEER_KEY_EXPONENT,
                "serverdata": self._server_data,
            }
        )
