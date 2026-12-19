from unittest import TestCase
from unittest.mock import patch

from core.settings import runtime_options
from frontends.gamespy.protocols.nat_negotiation.applications import (
    server_launcher as negotiation,
)
from frontends.relay.applications import server_launcher as relay


class ListenerTests(TestCase):
    def test_natneg_does_not_start_a_second_relay(self):
        with (
            patch.object(negotiation, "Service") as main,
            patch.object(relay, "Service") as extra,
            patch.dict(runtime_options, UNISPY_URS_ENABLED="1"),
        ):
            self.assertEqual(negotiation.services(), [main.return_value])
            extra.assert_not_called()

    def test_failed_control_bind_releases_relay_only(self):
        with (
            patch.object(negotiation, "Service") as main,
            patch.object(relay, "Node") as node,
            patch.object(relay, "token", return_value="a" * 32),
            patch.object(relay.ServiceBase, "__init__", side_effect=OSError),
        ):
            with self.assertRaises(OSError):
                relay.Service()
            node.return_value.close.assert_called_once()
            main.assert_not_called()
