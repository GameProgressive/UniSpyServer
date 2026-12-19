import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

from fastapi.routing import APIRoute

from backends.routers.gamespy.web_services import router
from core.configs import CONFIG
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications.client import Client


class ProviderTests(unittest.TestCase):
    def post(self, url, json):
        self.assertNotIn("private-token", str(json))
        route = next(
            r for r in router.routes if isinstance(r, APIRoute) and url.endswith(r.path)
        )
        request = route.endpoint.__annotations__["request"].model_validate(json)
        with patch(
            "backends.library.abstractions.handler_base.get_engine", return_value=None
        ):
            reply = route.endpoint(request)
        return 200, reply.model_dump(mode="json")

    def test_provider_soap(self):
        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", True))
        self.enterContext(
            patch(
                "frontends.library.abstractions.handler.backend.post_json",
                side_effect=self.post,
            )
        )
        for action, fields, message in (
            ("LoginPs3Cert", "<npticket><Value>private-token</Value></npticket>", None),
            ("LoginPs3CertWithGameId", "<npticket>private-token</npticket>", None),
            (
                "LoginFacebook",
                "<uid>1</uid><sessionKey>private-token</sessionKey><sessionSecret>secret</sessionSecret><apiKey>key</apiKey>",
                "Provider verification is unavailable",
            ),
            ("LoginFacebook", "<uid>0</uid>", "Invalid Facebook request"),
        ):
            with self.subTest(action=action):
                client = Client.__new__(Client)
                client.is_log_raw = True
                client.logger = Mock()
                client._log_prefix = ""
                client.send = Mock()
                client.log_current_class = Mock()
                client.log_debug = Mock()
                client.log_error = Mock()
                client.server_config = CONFIG.servers["WebServices"]
                client.connection = Mock(remote_ip="127.0.0.1", remote_port=25000)
                raw = HttpData(
                    path="/AuthService/AuthService.asmx",
                    headers={},
                    body=f'<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><{action} xmlns="http://gamespy.net/AuthService/"><gameid>1</gameid>{fields}</{action}></soap:Body></soap:Envelope>',
                )
                Client._create_switcher(client, raw).handle()
                response = client.send.call_args.args[0]
                response.build()
                http = response.sending_buffer
                self.assertNotIn("SessionToken", http.headers)
                self.assertNotIn("authToken", http.body)
                root = ET.fromstring(http.body)
                result = root.find(
                    f"./{{*}}Body/{{*}}{action}Response/{{*}}{action}Result"
                )
                assert result is not None
                self.assertEqual(result.findtext("{*}responseCode"), "7")
                self.assertEqual(result.findtext("{*}responseMsg"), message)
