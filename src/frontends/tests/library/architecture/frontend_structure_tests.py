import ast
from pathlib import Path
from unittest import TestCase

from pydantic import BaseModel

from frontends.library.transport import commands


class StructureTests(TestCase):
    def test_reference(self):
        root = Path(__file__).parents[3] / "gamespy/protocols/presence_search_player"
        for name in (
            "abstractions/handler",
            "abstractions/contracts",
            "aggregates/enums",
            "aggregates/exceptions",
            "applications/client",
            "applications/switcher",
            "applications/server_launcher",
            "applications/handlers",
            "contracts/requests",
            "contracts/results",
            "contracts/responses",
        ):
            self.assertTrue(ast.parse((root / (name + ".py")).read_text()).body)

    def test_command_round_trip(self):
        class Packet(BaseModel):
            value: int

        class Request(commands.RequestBase):
            model = Packet

        class Response(commands.ResponseBase):
            model = Packet

        class Echo(commands.PacketHandler):
            _request: Request
            _result: Packet
            _response: Response

        self.assertEqual(
            Echo(None, lambda path, data: data).execute("/echo", {"value": "42"}),
            Packet(value=42),
        )

    def test_all_listener_bindings(self):
        from core.contracts.dwc.services import ServiceName
        from core.contracts.listeners import ENDPOINTS
        from frontends.deployments.registry import service_type
        from frontends.dwc.registry import service_type as console
        from frontends.library.abstractions.server_launcher import ServiceBase

        for name, spec in ENDPOINTS.items():
            with self.subTest(name=name):
                cls = service_type(name)
                self.assertTrue(issubclass(cls, ServiceBase))
                self.assertIn(name, cls.listeners)
                self.assertEqual(
                    cls.protocol_client.__module__,
                    f"frontends.{spec.family}.protocols.{spec.module}.applications.client",
                )
        for listener in ServiceName:
            with self.subTest(name=listener):
                cls = console(listener)
                self.assertIn(listener.value, cls.listeners)
                self.assertTrue(issubclass(cls, ServiceBase))
                self.assertTrue(
                    cls.protocol_client.__module__.startswith(
                        "frontends.dwc.protocols."
                    )
                )

    def test_registered_protocol_clients(self):
        from importlib import import_module

        from core.contracts.dwc.services import ServiceName
        from core.contracts.listeners import ENDPOINTS
        from frontends.deployments.registry import service_type
        from frontends.dwc.registry import service_type as console
        from frontends.library.abstractions.client import ClientBase
        from frontends.library.abstractions.handler import CmdHandlerBase
        from frontends.library.abstractions.switcher import SwitcherBase

        services = [service_type(name) for name in ENDPOINTS]
        services.extend(console(service) for service in ServiceName)
        modules = {}
        for service in services:
            client = service.protocol_client
            package = service.__module__.rsplit(".", 1)[0]
            self.assertTrue(issubclass(client, ClientBase))
            self.assertEqual(client.__module__, package + ".client")
            self.assertTrue(issubclass(client.switcher_type, SwitcherBase))
            self.assertIs(client.dispatch_frame, ClientBase.dispatch_frame)
            self.assertIs(client.switcher_type.handle, SwitcherBase.handle)
            self.assertEqual(client.switcher_type.__module__, package + ".switcher")
            self.assertIs(modules.setdefault(package, client), client)
            handlers = vars(import_module(package + ".handlers"))
            concrete = [
                obj
                for obj in handlers.values()
                if isinstance(obj, type)
                and obj.__module__ == package + ".handlers"
                and obj.__name__.endswith("Handler")
            ]
            self.assertTrue(concrete, package)
            for handler in concrete:
                self.assertTrue(issubclass(handler, CmdHandlerBase), handler)
                self.assertIs(handler.handle, CmdHandlerBase.handle)
        self.assertEqual(len(modules), len(set(modules.values())))

    def test_typed_command_handlers(self):
        from importlib import import_module

        from core.contracts.listeners import ENDPOINTS
        from frontends.tests.support.command_contracts import SERVICES

        for module, (prefix, api) in SERVICES.items():
            family = next(x.family for x in ENDPOINTS.values() if x.module == module)
            switcher = import_module(
                f"frontends.{family}.protocols.{module}.applications.switcher"
            ).Switcher
            self.assertEqual(switcher.prefix, prefix)
            self.assertIs(switcher.api, api)
            self.assertEqual(set(switcher.handlers), set(api.REQUESTS))
            for op, model in api.REQUESTS.items():
                with self.subTest(module=module, operation=op):
                    handler = switcher.handlers[op]
                    self.assertTrue(issubclass(handler, commands.OperationHandler))
                    self.assertIs(handler.request_type.model, model)
                    self.assertIs(
                        handler.response_type.model, getattr(api, op + "Result")
                    )
