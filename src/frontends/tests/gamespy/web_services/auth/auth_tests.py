import hashlib
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.modules.auth.abstractions import (
    contracts as auth,
)
from frontends.gamespy.protocols.web_services.modules.auth.contracts.requests import (
    CreateUserAccountRequest,
    LoginProfileRequest,
    LoginPs3CertRequest,
    LoginRemoteAuthRequest,
    LoginUniqueNickRequest,
)

PASSWORD = b"synthetic-auth-fixture"
# Account creation and unique-nick login hash the decrypted hex representation.
ACCOUNT_DIGEST = hashlib.sha256(PASSWORD.hex().encode("ascii")).hexdigest()

LOGIN_PROFILE = """<?xml version="1.0" encoding="UTF-8"?><SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:ns1="http://gamespy.net/AuthService/"><SOAP-ENV:Body>
        <ns1:LoginProfileWithGameId>
            <ns1:version>1</ns1:version>
            <ns1:gameid>0</ns1:gameid>
            <ns1:partnercode>0</ns1:partnercode>
            <ns1:namespaceid>1</ns1:namespaceid>
            <ns1:email>spyguy@gamespy.com</ns1:email>
            <ns1:profilenick>spyguy</ns1:profilenick>
            <ns1:password>
                <ns1:Value>{cipher}</ns1:Value>
            </ns1:password>
        </ns1:LoginProfileWithGameId>
    </SOAP-ENV:Body></SOAP-ENV:Envelope>"""
LOGIN_PS3_CERT = """<?xml version="1.0" encoding="UTF-8"?>
            <SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/"
                xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                xmlns:ns1="http://gamespy.net/AuthService/">
                <SOAP-ENV:Body>
                    <ns1:LoginPs3Cert>
                        <ns1:version>0</ns1:version>
                        <ns1:gameid>0</ns1:gameid>
                        <ns1:namespaceid>1</ns1:namespaceid>
                        <ns1:partnercode>0001</ns1:partnercode>
                        <ns1:ps3sert>0</ns1:ps3sert>
                        <ns1:npticket>0001</ns1:npticket>
                    </ns1:LoginPs3Cert>
                </SOAP-ENV:Body>
            </SOAP-ENV:Envelope>"""

LOGIN_REMOTE_AUTH = """<?xml version="1.0" encoding="UTF-8"?>
            <SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/"
                xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                xmlns:ns1="http://gamespy.net/AuthService/">
                <SOAP-ENV:Body>
                    <ns1:LoginRemoteAuth>
                        <ns1:version>1</ns1:version>
                        <ns1:gameid>0</ns1:gameid>
                        <ns1:partnercode>0</ns1:partnercode>
                        <ns1:namespaceid>1</ns1:namespaceid>
                        <ns1:authtoken>XXXXXXXXXXX</ns1:authtoken>
                        <ns1:challenge>XXXXXXXXXXX</ns1:challenge>
                    </ns1:LoginRemoteAuth>
                </SOAP-ENV:Body>
            </SOAP-ENV:Envelope>"""

LOGIN_UNIQUENICK = """<?xml version="1.0" encoding="UTF-8"?>
            <SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/"
                xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                xmlns:ns1="http://gamespy.net/AuthService/">
                <SOAP-ENV:Body>
                    <ns1:LoginUniqueNick>
                        <ns1:version>1</ns1:version>
                        <ns1:partnercode>0</ns1:partnercode>
                        <ns1:namespaceid>1</ns1:namespaceid>
                        <ns1:uniquenick>spyguy</ns1:uniquenick>
                        <ns1:password>
                            <ns1:Value>{cipher}</ns1:Value>
                        </ns1:password>
                    </ns1:LoginUniqueNick>
                </SOAP-ENV:Body>
            </SOAP-ENV:Envelope>"""

CRYSIS = """<?xml version="1.0" encoding="UTF-8"?>
                        <SOAP-ENV:Envelope
                            xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
                            xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/"
                            xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                            xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                            xmlns:ns1="http://gamespy.net/AuthService/">
                            <SOAP-ENV:Body>
                                <ns1:LoginUniqueNick>
                                    <ns1:version>1</ns1:version>
                                    <ns1:partnercode>95</ns1:partnercode>
                                    <ns1:namespaceid>95</ns1:namespaceid>
                                    <ns1:uniquenick>spyguy</ns1:uniquenick>
                                    <ns1:password>
                                        <ns1:Value>{cipher}</ns1:Value>
                                    </ns1:password>
                                </ns1:LoginUniqueNick>
                            </SOAP-ENV:Body>
                        </SOAP-ENV:Envelope>"""

CREATE_USER_ACCOUNT = """<?xml version="1.0" encoding="UTF-8"?><SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:SOAP-ENC="http://schemas.xmlsoap.org/soap/encoding/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:ns1="http://gamespy.net/AuthService/"><SOAP-ENV:Body>
        <ns1:CreateUserAccount>
            <ns1:version>1</ns1:version>
            <ns1:partnercode>99</ns1:partnercode>
            <ns1:namespaceid>102</ns1:namespaceid>
            <ns1:email>4C84AA7017F21B0A5B83B56D6D06C86D22E93662@example.com</ns1:email>
            <ns1:profilenick>4C84AA7017F21B0A5B83</ns1:profilenick>
            <ns1:uniquenick>4C84AA7017F21B0A5B83B56D6D06C86D22E93662</ns1:uniquenick>
            <ns1:password>
                <ns1:Value>{cipher}</ns1:Value>
            </ns1:password>
        </ns1:CreateUserAccount>
    </SOAP-ENV:Body></SOAP-ENV:Envelope>"""


class AuthTests(unittest.TestCase):
    def encrypted_request(self, template: str) -> HttpData:
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        cipher = key.public_key().encrypt(PASSWORD, padding.PKCS1v15()).hex()
        self.enterContext(patch.object(auth, "_key_bytes", return_value=pem))
        return HttpData(path=None, headers=None, body=template.format(cipher=cipher))

    def test_create_user_account(self):
        request = CreateUserAccountRequest.gs_parse(
            self.encrypted_request(CREATE_USER_ACCOUNT)
        )
        self.assertEqual(request.version, 1)
        self.assertEqual(request.partner_code, 99)
        self.assertEqual(request.namespace_id, 102)
        self.assertEqual(request.nick, "4C84AA7017F21B0A5B83")
        self.assertEqual(request.uniquenick, "4C84AA7017F21B0A5B83B56D6D06C86D22E93662")
        self.assertEqual(request.email, request.uniquenick + "@example.com")
        self.assertEqual(request.password, ACCOUNT_DIGEST)

    def test_crysis_auth(self):
        request = LoginUniqueNickRequest.gs_parse(self.encrypted_request(CRYSIS))
        self.assertEqual(request.version, 1)
        self.assertEqual(request.partner_code, 95)
        self.assertEqual(request.namespace_id, 95)
        self.assertEqual(request.uniquenick, "spyguy")
        self.assertEqual(request.password, ACCOUNT_DIGEST)

    def test_login_profile(self):
        request = LoginProfileRequest.gs_parse(self.encrypted_request(LOGIN_PROFILE))
        self.assertEqual(1, request.version)
        self.assertEqual(0, request.game_id)
        self.assertEqual(0, request.partner_code)
        self.assertEqual(1, request.namespace_id)
        self.assertEqual("spyguy@gamespy.com", request.email)
        self.assertEqual("spyguy", request.nick)
        self.assertEqual(request.password, hashlib.md5(PASSWORD).hexdigest())

    def test_login_ps3_cert(self):
        request = LoginPs3CertRequest.gs_parse(
            HttpData(body=LOGIN_PS3_CERT, headers=None, path=None)
        )
        self.assertEqual(0, request.version)
        self.assertEqual(0, request.game_id)
        self.assertEqual(1, request.partner_code)
        self.assertEqual(1, request.namespace_id)
        self.assertEqual("0", request.ps3_cert)
        self.assertEqual("0001", request.npticket)

    def test_remote_auth(self):
        request = LoginRemoteAuthRequest.gs_parse(
            HttpData(path=None, headers=None, body=LOGIN_REMOTE_AUTH)
        )
        self.assertEqual(1, request.version)
        self.assertEqual(0, request.game_id)
        self.assertEqual(0, request.partner_code)
        self.assertEqual(1, request.namespace_id)
        self.assertEqual("XXXXXXXXXXX", request.auth_token)
        self.assertEqual("XXXXXXXXXXX", request.challenge)

    def test_login_uniquenick(self):
        request = LoginUniqueNickRequest.gs_parse(
            self.encrypted_request(LOGIN_UNIQUENICK)
        )
        self.assertEqual(1, request.version)
        self.assertEqual(0, request.partner_code)
        self.assertEqual(1, request.namespace_id)
        self.assertEqual("spyguy", request.uniquenick)
        self.assertEqual(request.password, ACCOUNT_DIGEST)


if __name__ == "__main__":
    unittest.main()
