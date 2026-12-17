import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from core.deployments import DEPLOYMENTS
from core.settings import load_directory, protocol_defaults


class ModuleSettingsTests(unittest.TestCase):
    def test_json_cannot_change_protocol_behavior(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("defaults", "gamespy", "backend"):
                path = root / (name + ".json")
                path.write_text('{"options":{"chat":{"operator_ids":"42"}}}')
                with self.assertRaisesRegex(ValueError, "Legacy options"):
                    load_directory(root)
                path.unlink()

    def test_duplicate_json_fields(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gamespy.json").write_text('{"servers":{},"servers":{}}')
            with self.assertRaisesRegex(ValueError, "Duplicate configuration field"):
                load_directory(root)

    def test_deployments_are_isolated(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, sections in DEPLOYMENTS.items():
                modules, options = protocol_defaults(name, root)
                for section, fields in sections.items():
                    for key, value in fields.items():
                        self.assertEqual(
                            options[f"UNISPY_{section}_{key}".upper()], str(value)
                        )
                self.assertEqual(modules.common.urs.max_sessions, 4096)
            modules, options = protocol_defaults(None, root)
            self.assertNotIn("UNISPY_FESL_TLS", options)
            self.assertFalse(modules.gamespy.qr.query_probe)
            self.assertEqual(options["UNISPY_QR_QUERY_PROBE"], "0")

    def test_credentials_are_separate_from_protocol_defaults(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gamespy_pcm").mkdir()
            (root / "gamespy_pcm/bfmc.signing_key").write_text("private-value")
            modules, options = protocol_defaults(None, root)
            self.assertEqual(modules.gamespy.bfmc.signing_key, "private-value")
            self.assertEqual(options["UNISPY_BFMC_SIGNING_KEY"], "private-value")
            self.assertNotIn("private-value", repr(modules))
