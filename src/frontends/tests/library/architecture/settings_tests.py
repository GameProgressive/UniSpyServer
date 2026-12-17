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

    def test_optional_listeners_are_not_implicitly_enabled(self):
        from unittest.mock import patch

        from core.settings import runtime_options
        from frontends.deployments.launcher import selected
        from frontends.deployments.ssl_edge.server_launcher import enabled
        from frontends.nintendo_wifi_connection.server_launcher import (
            selected as dwc_selected,
        )

        with patch.dict(runtime_options, {}, clear=True):
            for group in ("ea", "sce", "publishers"):
                self.assertEqual(selected(group), [])
                self.assertTrue(selected(group, standalone=True))
            self.assertEqual(dwc_selected(), [])
            self.assertTrue(dwc_selected(standalone=True))
            self.assertFalse(enabled())

    def test_all_services_bind_their_configured_transport(self):
        from contextlib import ExitStack
        from unittest.mock import patch

        from core.configs import CONFIG
        from core.contracts.nintendo_wifi_connection.services import (
            GENERATIONS,
            ServiceName,
        )
        from core.contracts.listeners import ENDPOINTS
        from frontends.deployments.registry import service_type
        from frontends.nintendo_wifi_connection.registry import service_type as console
        from frontends.library.network.http_handler import HttpService
        from frontends.library.network.tcp_handler import TcpService
        from frontends.library.network.udp_handler import UdpService

        for name in [*ENDPOINTS, *ServiceName]:
            with self.subTest(name=name), ExitStack() as stack:
                spec = ENDPOINTS.get(name)
                config = CONFIG.servers[name]
                self.assertEqual(config.server_name, name)
                self.assertEqual(config.protocol, spec.family if spec else "dwc")
                self.assertGreater(config.listening_port, 0)
                if name == "CNCMangler":
                    continue  # Needs four consecutive ports, checked separately.
                stack.enter_context(
                    patch.object(config, "listening_address", "127.0.0.1")
                )
                stack.enter_context(patch.object(config, "listening_port", 0))
                if spec:
                    service = service_type(name)()
                    transport = spec.transport
                else:
                    service = console(name)()
                    transport = "tcp" if name in GENERATIONS else "http"
                stack.callback(service.stop)
                expected = {"udp": UdpService, "http": HttpService}.get(
                    transport, TcpService
                )
                self.assertIsInstance(service._network_server, expected)
                self.assertEqual(service.config.server_id, config.server_id)
                self.assertGreater(service.config.listening_port, 0)
                self.assertEqual(config.listening_port, 0)

    def test_multiple_binds_share_routing_and_keep_separate_ids(self):
        from unittest.mock import patch
        from uuid import uuid4

        from core.configs import CONFIG
        from frontends.deployments.launcher import build

        first = CONFIG.servers["NWMaster"].model_copy(
            update={"listening_address": "127.0.0.1", "listening_port": 0}
        )
        second = first.model_copy(
            update={"listening_address": "127.0.0.2", "server_id": uuid4()}
        )
        with patch.dict(CONFIG.servers, NWMaster=first, NWMasterSecondary=second):
            services = build(["NWMaster"], "publishers", True)
            for service in services:
                self.addCleanup(service.stop)
            self.assertEqual(
                [service.config.server_id for service in services],
                [first.server_id, second.server_id],
            )
            self.assertIs(services[0].routing, services[1].routing)

    def test_mangler_reserves_and_releases_four_adjacent_ports(self):
        import socket
        from contextlib import ExitStack
        from unittest.mock import patch

        from core.configs import CONFIG
        from frontends.electronic_arts.protocols.command_and_conquer_mangler.applications.server_launcher import (
            Service,
        )

        host = "127.0.0.1"
        for _ in range(32):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.bind((host, 0))
                base = probe.getsockname()[1]
            if base > 65532:
                continue
            entry = CONFIG.servers["CNCMangler"].model_copy(
                update={"listening_address": host, "listening_port": base}
            )
            try:
                with patch.dict(CONFIG.servers, CNCMangler=entry):
                    service = Service()
            except OSError:
                continue
            try:
                for port in range(base, base + 4):
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                        with self.assertRaises(OSError):
                            probe.bind((host, port))
            finally:
                service.stop()
            with ExitStack() as stack:
                for port in range(base, base + 4):
                    sock = stack.enter_context(
                        socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    )
                    sock.bind((host, port))
            return
        self.fail("Could not allocate four adjacent UDP ports")
