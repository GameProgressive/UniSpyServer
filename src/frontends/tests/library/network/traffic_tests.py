"""Check client attribution, single-line logging and HTTP failures at the transport."""

import ast
import json
import unittest
from unittest.mock import Mock

import requests

from core.exceptions.general import UniSpyException
from frontends.library.abstractions.client import ClientBase
from frontends.library.network.backend_client import BackendClient
from frontends.library.network.traffic import traffic_client


def client():
    peer = ClientBase.__new__(ClientBase)
    peer.logger = Mock()
    peer._log_prefix = "[test]"
    peer.is_log_raw = True
    return peer


class BackendTrafficTests(unittest.TestCase):
    url = "http://127.0.0.1:8080/SCE/NP/DisconnectHandler"

    def setUp(self):
        self.peer = client()
        self.backend = BackendClient()
        self.session = Mock()
        self.backend._local.session = self.session

    def reply(self, status, body):
        response = requests.Response()
        response.status_code = status
        response._content = body
        self.session.post.return_value = response
        return response

    def lines(self, peer):
        return [call.args[0] for call in peer.logger.info.call_args_list]

    def test_json_round_trip_including_error_responses(self):
        request = {"data": {"password": "fixture", "items": ["中文\n", "x" * 400]}}
        result = {"result": {"token": "test-token", "values": [None, False, 3]}}
        for status in (200, 400, 450, 500, 503):
            peer = client()
            with self.subTest(status=status), traffic_client(peer):
                self.reply(status, json.dumps(result, indent=2).encode())
                self.assertEqual(
                    self.backend.post_json(self.url, json=request), (status, result)
                )
                upload, fetch = self.lines(peer)
                for line, direction, code, expected in (
                    (upload, "upload", "POST", request),
                    (fetch, "fetch", status, result),
                ):
                    prefix = (
                        f"{'[test]':<23} {f'[{direction}]':<12}: [{self.url}] {code} "
                    )
                    self.assertTrue(line.startswith(prefix))
                    self.assertEqual(len(line.splitlines()), 1)
                    self.assertEqual(json.loads(line[len(prefix) :]), expected)

    def test_preencoded_request_and_binary_result(self):
        body = b"\x00\xfftest\n"
        response = self.reply(200, body)
        with traffic_client(self.peer):
            self.assertIs(self.backend.post(self.url, data=b'{"id":7}'), response)
        upload, fetch = self.lines(self.peer)
        self.assertEqual(json.loads(upload.split(" POST ")[1]), {"id": 7})
        self.assertEqual(
            ast.literal_eval(json.loads(fetch.split(" 200 ")[1])["body"]), body
        )

    def test_timeout_restores_original_client_without_retry(self):
        inner = client()
        with traffic_client(self.peer):
            with self.assertRaises(UniSpyException), traffic_client(inner):
                self.session.post.side_effect = requests.Timeout("test timeout")
                self.backend.post(self.url, json={})
            self.session.post.assert_called_once()
            self.backend._local.session = self.session
            self.session.post.side_effect = None
            self.reply(200, b"{}")
            self.backend.post(self.url, json={})
        self.assertEqual(len(self.lines(inner)), 2)
        self.assertEqual(len(self.lines(self.peer)), 2)
        failure = json.loads(self.lines(inner)[1].split(" ERROR ")[1])
        self.assertEqual(failure["error"], "Timeout")
        self.assertIn("] 200 {}", self.lines(self.peer)[1])
