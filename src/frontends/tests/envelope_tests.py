import unittest
from unittest.mock import Mock
from uuid import NAMESPACE_URL, uuid5

from pydantic import ValidationError

import backends.library.abstractions.contracts as lib
import core.contracts.base as core
from frontends.library.network.envelope import bind_sender


class EnvelopeTests(unittest.TestCase):
    def test_client_info_comes_from_listener(self):
        send = Mock()
        sid = uuid5(NAMESPACE_URL, "test")
        post = bind_sender(send, sid, "192.0.2.4", 1234)
        post("/test", {"data": {"value": 3}, "client_port": 9999, "client_ip": "bad"})
        path, body = send.call_args.args
        self.assertEqual(path, "/test")
        self.assertEqual(
            body,
            {
                "info": {
                    "server_id": str(sid),
                    "client_ip": "192.0.2.4",
                    "client_port": 1234,
                },
                "data": {"command": {"value": 3}},
            },
        )
        with self.assertRaises(ValidationError):
            lib.RequestBase.model_validate(
                dict(body, page=1, data={"raw_request": "", "command_name": "test"})
            )
        with self.assertRaises(ValidationError):
            core.ClientInfo.model_validate(dict(body["info"], client_port=0))
