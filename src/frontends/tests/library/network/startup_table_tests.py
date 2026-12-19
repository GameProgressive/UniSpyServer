from unittest import TestCase
from unittest.mock import Mock, patch

from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory


def listener(protocol: str, name: str, port: int) -> ServiceBase:
    service = Mock(spec=ServiceBase)
    service.logger_name = f"{protocol}.{name.lower()}"
    service.config = Mock(
        protocol=protocol,
        server_name=name,
        listening_address="127.0.0.1",
        listening_port=port,
    )
    return service


class StartupTableTests(TestCase):
    def setUp(self):
        self.enterContext(patch("core.log_manager.LogManager.configure_widths"))

    def test_grouped_display_preserves_registration_and_start_order(self):
        services = [
            listener("gamespy", "WebServices", 18443),
            listener("ea", "Theater", 18275),
            listener("relay", "URS", 30720),
            listener("gamespy", "Chat", 6667),
            listener("gamespy", "WebServices", 18080),
        ]
        original = services.copy()
        factory = ServicesFactory(services)
        lines = str(factory._startup_table()).splitlines()
        self.assertEqual(
            [i for i, line in enumerate(lines) if line == lines[0]], [0, 2, 4, 6, 10]
        )
        self.assertEqual(
            [line.split() for line in lines[3:] if line.startswith("|")],
            [
                ["|", module, "|", name, "|", "127.0.0.1", "|", str(port), "|"]
                for module, name, port in [
                    ("unispy", "UniSpyRelay", 30720),
                    ("ea", "Theater", 18275),
                    ("gamespy", "Chat", 6667),
                    ("gamespy", "WebServices", 18080),
                    ("gamespy", "WebServices", 18443),
                ]
            ],
        )
        self.assertEqual(services, original)
        self.assertEqual(services[2].config.protocol, "relay")
        self.assertEqual(services[2].config.server_name, "URS")

    def test_single_module_has_no_extra_dividers(self):
        factory = ServicesFactory(
            [
                listener("gamespy", "Chat", 6667),
                listener("gamespy", "NatNegotiation", 27901),
            ]
        )
        lines = str(factory._startup_table()).splitlines()
        self.assertEqual(lines.count(lines[0]), 3)
