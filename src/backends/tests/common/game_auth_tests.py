from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

import httpx
from pydantic import ValidationError

from backends.services import game_auth
from core import configs
from core.configs import AuthenticationConfig
from core.contracts.electronic_arts.frames import Frame


class GameAuthTests(TestCase):
    def setUp(self):
        self.uid = str(uuid4())
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(configs, "CONFIG_DIR", root / "config"))
        self.key = root / "credentials/common/unispynet.key"
        self.post = self.enterContext(patch.object(game_auth.httpx, "post"))
        self.post.return_value.status_code = 200
        self.response = {"account_id": self.uid, "username": "player"}
        self.post.return_value.json.return_value = self.response

    def enable(self):
        self.key.parent.mkdir(parents=True, exist_ok=True)
        self.key.write_text("x" * 32)
        config = AuthenticationConfig(
            mode="unispynet", origin="https://example.org", timeout=3
        )
        self.assertNotIn("x" * 32, config.model_dump_json())
        self.enterContext(patch.object(game_auth, "settings", return_value=config))

    def login(self):
        return game_auth.redeem(
            "player", "gp-login", "proof", game_auth.marker(self.uid)
        )

    def test_default_never_contacts_network(self):
        config = configs.BackendConfig.model_validate(
            {
                "is_check_public_ip": False,
                "postgresql": {
                    "server": "db",
                    "port": 5432,
                    "database": "db",
                    "username": "test",
                    "password": "",
                    "ssl_mode": "allow",
                },
            }
        )
        self.assertEqual(config.authentication.mode, "local")
        with patch.object(game_auth, "settings", return_value=config.authentication):
            self.assertTrue(game_auth.allows_password("local"))
            self.assertFalse(game_auth.allows_password(game_auth.marker(self.uid)))
            self.assertIsNone(self.login())
            self.assertIsNone(game_auth.redeem("user", "code", "123456"))
            self.post.assert_not_called()

    def test_invalid_configuration(self):
        for data in (
            {"mode": "other"},
            {"games": {}},
            {"mode": "unispynet", "origin": "https://example.org"},
        ):
            with self.assertRaises(ValidationError):
                AuthenticationConfig.model_validate(data)
        self.enable()
        for origin in (
            "",
            "http://example.org",
            "https://name@example.org",
            "https://example.org/path",
        ):
            with self.assertRaises(ValidationError):
                AuthenticationConfig(mode="unispynet", origin=origin)

    def test_bound_account_and_server_proof(self):
        self.enable()
        self.assertIsNone(self.login())
        self.response["server_proof"] = "reply"
        self.assertEqual(self.login(), self.response)
        self.assertFalse(self.post.call_args.kwargs["follow_redirects"])
        self.assertEqual(self.post.call_args.kwargs["json"]["account"], self.uid)
        self.response["account_id"] = str(uuid4())
        self.assertIsNone(self.login())
        self.response["legacy_account_id"] = self.uid
        self.assertEqual(self.login(), self.response)

    def test_no_password_fallback(self):
        self.enable()
        self.assertFalse(game_auth.allows_password("local"))
        self.assertIsNone(game_auth.redeem("player", "code", "123456", "local"))
        self.post.assert_not_called()
        self.post.side_effect = httpx.ConnectTimeout("offline")
        self.assertIsNone(game_auth.redeem("player", "code", "123456"))
        self.assertEqual(
            self.post.call_args.args[0], "https://example.org/api/v1/auth/game"
        )
        self.assertEqual(self.post.call_args.kwargs["timeout"], 3)
        self.assertEqual(self.post.call_args.kwargs["json"]["code"], "123456")

    def test_frontend_identity_must_match_game_login(self):
        self.enable()
        other = str(uuid4())
        with patch.object(game_auth, "subject", return_value=other):
            self.assertIsNone(game_auth.redeem("player", "code", "123456"))
            self.assertEqual(self.post.call_args.kwargs["json"]["account"], other)
        with patch.object(game_auth, "subject", return_value=self.uid):
            self.assertEqual(
                game_auth.redeem("player", "code", "123456"), self.response
            )

    def test_ea_existing_local_account(self):
        from backends.protocols.electronic_arts.fesl import account

        db = MagicMock()
        with (
            patch.object(account.storage, "select_fesl_personas") as lookup,
            patch.object(account.credentials, "verify", return_value=False) as verify,
        ):
            lookup.return_value.mappings.return_value.all.return_value = [
                {"account_grant": "local"}
            ]
            frame = Frame(
                kind="acct", identifier=1, fields={"name": "user", "password": "123456"}
            )
            with patch.object(
                game_auth, "settings", return_value=AuthenticationConfig()
            ):
                account.login(db, "test", frame, "test-session")
                verify.assert_called_once()
            self.enable()
            self.assertNotIn("lkey", account.login(db, "test", frame, "test-session"))
            verify.assert_called_once()
            self.post.assert_not_called()
