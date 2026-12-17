import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from core.settings import load_directory


class ModuleSettingsTests(unittest.TestCase):
    def test_json_values_override_container_defaults(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "defaults.json").write_text(
                '{"options":{"service":{"port":1,"enabled":true}}}'
            )
            (root / "service.json").write_text(
                '{"options":{"service":{"port":2,"enabled":null,"debug":false}}}'
            )
            docs, _, options = load_directory(root)
            self.assertNotIn("backend", docs)
            self.assertEqual(
                options,
                {
                    "UNISPY_SERVICE_PORT": "2",
                    "UNISPY_SERVICE_ENABLED": "1",
                    "UNISPY_SERVICE_DEBUG": "0",
                },
            )

    def test_ambiguous_configuration_is_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            one = root / "one.json"
            one.write_text('{"options":{},"options":{}}')
            with self.assertRaisesRegex(ValueError, "Duplicate configuration field"):
                load_directory(root)
            one.write_text('{"options":{"service":{"port":null}}}')
            (root / "two.json").write_text(one.read_text())
            with self.assertRaisesRegex(ValueError, "Duplicate setting"):
                load_directory(root)

    def test_private_options_extend_only_their_module(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "private").mkdir()
            (root / "gamespy.json").write_text(
                '{"options":{"chat":{"operator_ids":"12,34"}}}'
            )
            (root / "private/gamespy_pcm.json").write_text(
                '{"options":{"bfmc":{"signing_key":"private-value"}}}'
            )
            (root / "common.json").write_text(
                '{"options":{"urs":{"max_sessions":"45"}}}'
            )
            docs, _, _ = load_directory(root)
            modules = docs["_modules"]
            self.assertEqual(modules.gamespy.chat.operator_ids, "12,34")
            self.assertEqual(modules.gamespy.bfmc.signing_key, "private-value")
            self.assertNotIn("private-value", repr(modules))
            self.assertEqual(modules.common.urs.max_sessions, 45)

    def test_invalid_module_fields_fail_at_load(self):
        with TemporaryDirectory() as tmp:
            config = Path(tmp) / "common.json"
            for options in ('{"urs":{"max_sessions":"bad"}}', '{"fesl":{"tls":"on"}}'):
                config.write_text('{"options":' + options + "}")
                with self.assertRaises(ValueError):
                    load_directory(config.parent)
