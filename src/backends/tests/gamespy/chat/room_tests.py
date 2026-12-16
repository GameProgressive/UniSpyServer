import unittest

from fastapi.testclient import TestClient

from backends.routers.home import app

from . import request_dumps as req_dump

client = TestClient(app)


class RoomTest(unittest.TestCase):
    def test_sdk(self):

        for c1, c2, route in zip(
            req_dump.test_sdk_client1_msg,
            req_dump.test_sdk_client2_msg,
            req_dump.test_sdk_api,
        ):
            client.post(url=route, json=c1)
            client.post(url=route, json=c2)

    def test_peer(self):
        """
        peer test in gamespy sdk
        """

        for m, route in zip(req_dump.test_peer_msg, req_dump.test_peer_api):
            print(route)
            client.post(url=route, json=m)


if __name__ == "__main__":
    test = RoomTest()
    test.test_sdk()
