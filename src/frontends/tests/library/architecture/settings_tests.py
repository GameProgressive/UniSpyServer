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
