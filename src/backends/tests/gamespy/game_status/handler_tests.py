import unittest

from backends.protocols.gamespy.game_status.handlers import AuthGameHandler
from backends.protocols.gamespy.game_status.requests import AuthGameRequest
from . import request_dumps as req_dp
from backends.tests.support.utils import add_headers


class HandlerTests(unittest.TestCase):
    def test_auth_game(self):
        request = add_headers(req_dp.test_auth_game_raw)
        req = AuthGameRequest(**request)
        req.data.issued_token = "12345"
        h = AuthGameHandler(req)
        h.handle()
        pass
