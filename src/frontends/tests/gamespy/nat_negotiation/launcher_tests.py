from unittest import TestCase
from unittest.mock import patch

from core.settings import runtime_options
from frontends.gamespy.protocols.nat_negotiation.applications import (
    server_launcher as negotiation,
)
from frontends.gamespy.protocols.nat_negotiation.session_relay.applications import (
    server_launcher as relay,
)


class ListenerTests(TestCase):
    def test_optional_relay_has_one_owner(self):
        with (
            patch.object(negotiation, "Service") as main,
            patch.object(relay, "Service") as extra,
            patch.dict(runtime_options, UNISPY_URS_ENABLED="0"),
        ):
            self.assertEqual(negotiation.services(), [main.return_value])
            extra.assert_not_called()
            runtime_options["UNISPY_URS_ENABLED"] = "1"
            self.assertEqual(
                negotiation.services(), [main.return_value, extra.return_value]
            )
            extra.assert_called_once()

    def test_failed_control_bind_releases_listener(self):
        with (
            patch.object(negotiation, "Service") as main,
            patch.object(relay, "Service", side_effect=OSError),
            patch.dict(runtime_options, UNISPY_URS_ENABLED="1"),
        ):
            with self.assertRaises(OSError):
                negotiation.services()
            main.return_value.stop.assert_called_once()
