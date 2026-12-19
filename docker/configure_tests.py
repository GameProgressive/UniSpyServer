"""Exercise the standalone installer without touching deployment credentials."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from configure import configure


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1] / "common"
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.config = self.root / "common/config"
        self.config.mkdir(parents=True)
        (self.root / "docker/compose").mkdir(parents=True)
        shutil.copy(source / "backend.example.json", self.root / "common")
        for name in ("logging", "gamespy", "relay", "unittest"):
            shutil.copy(source / "config" / (name + ".json"), self.config)

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def read_backup(self, name):
        return json.loads(
            (self.root / "common/legacy-settings" / (name + ".json")).read_text()
        )

    def read(self, name):
        return json.loads((self.config / (name + ".json")).read_text())

    def test_initialization_and_upgrade_are_stable(self):
        configure(self.root, False)
        token = self.root / "common/credentials/relay/urs.api_token"
        self.assertGreaterEqual(len(token.read_text()), 32)
        before = self.snapshot()
        with self.assertRaises(SystemExit):
            configure(self.root, False)
        configure(self.root, True)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.root / "common/credentials/tls").exists())

    def test_existing_secrets_and_operator_list(self):
        data = json.loads((self.root / "common/backend.example.json").read_text())
        data["postgresql"].update(password="keep", trust_server_cert=False)
        data["options"] = {
            "relay": {"signing_key": "a" * 32},
            "chat": {"operator_ids": "42,52"},
        }
        (self.config / "backend.json").write_text(json.dumps(data))
        (self.config / "bfmc.json").write_text(
            json.dumps({"options": {"bfmc": {"signing_key": "b" * 32}}})
        )
        (self.config / "relay.json").write_text(
            json.dumps({"options": {"urs": {"api_token": "c" * 32}}})
        )
        configure(self.root, True)
        self.assertEqual(self.read("backend")["postgresql"]["password"], "keep")
        self.assertNotIn("trust_server_cert", self.read("backend")["postgresql"])
        self.assertEqual(
            self.read_backup("backend")["options"]["chat"]["operator_ids"], "42,52"
        )
        self.assertEqual(
            (self.root / "common/credentials/common/relay.signing_key").read_text(),
            "a" * 32,
        )
        self.assertEqual(
            (self.root / "common/credentials/gamespy_pcm/bfmc.signing_key").read_text(),
            "b" * 32,
        )
        self.assertEqual(
            (self.root / "common/credentials/relay/urs.api_token").read_text(), "c" * 32
        )
        before = self.snapshot()
        configure(self.root, True)
        self.assertEqual(before, self.snapshot())

    def test_conflict_does_not_modify_files(self):
        configure(self.root, False)
        (self.config / "bfmc.json").write_text(
            '{"options":{"bfmc":{"signing_key":"different"}}}'
        )
        before = self.snapshot()
        with self.assertRaisesRegex(SystemExit, "Conflicting bfmc.signing_key"):
            configure(self.root, True)
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
