import datetime
import os
from pathlib import Path
from typing import TYPE_CHECKING, cast

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, generate_private_key

import frontends.gamespy.protocols.web_services.abstractions.contracts as lib
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.aggregations.soap_envelop import (
    SoapEnvelop,
)
from frontends.gamespy.protocols.web_services.modules.auth.aggregates.enums import (
    AuthCode,
    CommandName,
)
from frontends.gamespy.protocols.web_services.modules.auth.aggregates.exceptions import (
    ParseException,
)

NAMESPACE = "http://gamespy.net/AuthService/"
PEER_KEY_EXPONENT = "010001"
SERVER_DATA = "95980bf5011ce73f2866b995a272420c36f1e8b4ac946f0b5bfe87c9fef0811036da00cfa85e77e00af11c924d425ec06b1dd052feab1250376155272904cbf9da831b0ce3d52964424c0a426b869e2c0ad11ffa3e70496e27ea250adb707a96b3496bff190eafc0b6b9c99db75b02c2a822bb1b5b3d954e7b2c0f9b1487e3e1"
"""
server data can be arbitrary hex string
"""
SIGNATURE_PREFIX = "0001FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF003020300C06082A864886F70D020505000410"
"""
using to append the length of signature
"""


def _key_bytes() -> bytes:
    # The SDK must use the matching public modulus.
    return Path(os.environ["UNISPY_AUTH_KEY"]).read_bytes()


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


class RequestBase(lib.RequestBase):
    version: int
    partner_code: int
    namespace_id: int
    game_id: int | None
    command_name: CommandName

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


class ResultBase(lib.ResultBase):
    response_code: int = 0


class LoginResultBase(ResultBase):
    response_code: int = 0
    length: int = 303
    """
    the length of certificate tag and its childen\n
    currently hard coded, no effect on anything
    """
    user_id: int
    profile_id: int
    profile_nick: str
    unique_nick: str
    version: int
    namespace_id: int
    partner_code: int
    cdkey_hash: str | None = None
    session_token: str
    command_name: CommandName
    """
    c# version data, equal to pcm login_ticket
    """


class LoginResponseBase(lib.ResponseBase):
    _result: LoginResultBase
    _content: SoapEnvelop
    _expiretime: int

    def __init__(self, result: LoginResultBase) -> None:
        assert isinstance(result, LoginResultBase)
        super().__init__(result)
        self._expiretime = int(
            (
                datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(days=1)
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
        peer = generate_private_key(public_exponent=65537, key_size=1024).private_numbers()
        self._peer_modulus = f"{peer.public_numbers.n:0256X}"
        self._peer_private = f"{peer.d:0256X}"
        self._content.add("peerkeymodulus", self._peer_modulus)
        self._content.add("peerkeyexponent", PEER_KEY_EXPONENT)
        self._content.add("serverdata", SERVER_DATA)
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
        """return md5 str"""
        data_to_hash = bytearray()
        data_to_hash.extend(self._result.length.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._result.version.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._result.partner_code.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._result.namespace_id.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._result.user_id.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._result.profile_id.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._expiretime.to_bytes(4, byteorder="little"))
        data_to_hash.extend(self._result.profile_nick.encode("ascii"))
        data_to_hash.extend(self._result.unique_nick.encode("ascii"))
        if self._result.cdkey_hash is not None:
            data_to_hash.extend(self._result.cdkey_hash.encode("ascii"))

        data_to_hash.extend(bytes.fromhex(self._peer_modulus))
        data_to_hash.extend(int(PEER_KEY_EXPONENT, 16).to_bytes(3))
        # server data should be convert to bytes[128] then added to list
        data_to_hash.extend(bytes.fromhex(SERVER_DATA))

        return bytes(data_to_hash)

