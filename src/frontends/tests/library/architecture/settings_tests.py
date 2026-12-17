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

    def test_profiles_supply_defaults_without_selecting_listeners(self):
        from core.deployments import deployment_profile

        self.assertIsNone(deployment_profile([]))
        self.assertEqual(deployment_profile(["--deployment=ea"]), "ea")
        for args in (["--deployment=unknown"], ["--deployment=sce", "--deployment=ea"]):
            with self.assertRaises(ValueError):
                deployment_profile(args)
        for sections in DEPLOYMENTS.values():
            for fields in sections.values():
                self.assertNotIn("services", fields)

    def test_all_services_bind_their_configured_transport(self):
        from contextlib import ExitStack
        from unittest.mock import patch

        from core.configs import CONFIG
        from core.contracts.nintendo_wifi_connection.services import (
            GENERATIONS,
            ServiceName,
        )
        from core.contracts.listeners import ENDPOINTS
        from frontends.tests.support.gateway_listeners import service_type
        from frontends.tests.support.console_listeners import service_type as console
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

    def test_theater_owns_only_its_four_listeners(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        from core.configs import CONFIG
        from frontends.electronic_arts.protocols.theater.applications.server_launcher import (
            services,
        )

        names = ["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"]
        configs = {
            name: CONFIG.servers[name].model_copy(
                update={"listening_address": "127.0.0.1", "listening_port": 0}
            )
            for name in names
        }
        with patch.dict(CONFIG.servers, configs, clear=True), ExitStack() as cleanup:
            listeners = services()
            for listener in listeners:
                cleanup.callback(listener.stop)
            self.assertEqual([s.config.server_name for s in listeners], names)
            self.assertEqual(len({s.config.server_id for s in listeners}), 4)
            self.assertEqual(len({id(getattr(s, "routing")) for s in listeners}), 1)

    def test_partial_launch_releases_open_listeners(self):
        from unittest.mock import patch
        from frontends.electronic_arts.protocols.fesl.applications import (
            server_launcher as fesl,
        )

        with (
            patch.object(fesl, "Service") as first,
            patch.object(fesl, "FESLServerService", side_effect=OSError),
        ):
            with self.assertRaises(OSError):
                fesl.services()
            first.return_value.stop.assert_called_once_with()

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
