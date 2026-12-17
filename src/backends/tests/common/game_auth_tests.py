from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from backends.services import game_auth


class GameAuthTests(TestCase):
    def setUp(self):
        self.gid = str(uuid4())
        self.uid = str(uuid4())
        self.config = dict(
            origin="https://example.org", key="x" * 32, games={"gamespy:test": self.gid}
        )
        self.enterContext(patch.object(game_auth, "settings", return_value=self.config))
        self.post = self.enterContext(patch.object(game_auth.httpx, "post"))
        self.post.return_value.status_code = 200
        self.response = dict(
            service="gamespy", game_id=self.gid, account_id=self.uid, username="player"
        )
        self.post.return_value.json.return_value = self.response

    def login(self):
        return game_auth.redeem(
            "gamespy:test", "player", "gp-login", "proof", game_auth.marker(self.uid)
        )

    def test_bound_account_and_server_proof(self):
        self.assertIsNone(self.login())
        self.response["server_proof"] = "reply"
        self.assertEqual(self.login(), self.response)
        self.assertFalse(self.post.call_args.kwargs["follow_redirects"])
        self.assertEqual(self.post.call_args.kwargs["json"]["account"], self.uid)
        self.response["account_id"] = str(uuid4())
        self.assertIsNone(self.login())

    def test_insecure_origin_or_missing_mapping(self):
        self.config["origin"] = "http://example.org"
        self.assertIsNone(self.login())
        self.config["origin"] = "https://example.org"
        self.config["games"] = {}
        self.assertFalse(game_auth.configured("gamespy:test"))
        self.assertIsNone(self.login())
        self.post.assert_not_called()
