import ast
from pathlib import Path
from unittest import TestCase

from pydantic import BaseModel

from frontends.library.service_names import frontend_package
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

        class Request(Packet, commands.RequestBase):
            @staticmethod
            def gs_parse(raw_request: dict | BaseModel) -> "Request":
                data = commands.RequestBase.gs_parse(raw_request)
                data_dict = data.model_dump()
                return Request(**data_dict)

        class Response(commands.ResponseBase):
            _result: Packet

            def build(self) -> None:
                self.sending_buffer = self._result

        class Echo(commands.PacketHandler):
            _request: Request
            _result: Packet
            _response: Response

        self.assertEqual(
            Echo(None, lambda path, data: data).execute("/echo", {"value": "42"}),
            Packet(value=42),
        )

    def test_all_listener_bindings(self):
        from unittest.mock import patch

        from core.contracts.listeners import ENDPOINTS
        from core.contracts.nintendo_wifi_connection.services import ServiceName
        from frontends.library.abstractions.server_launcher import ServiceBase
        from frontends.tests.support.console_listeners import service_type as console
        from frontends.tests.support.gateway_listeners import service_type
        from frontends.tests.support.listener_binding import client_type

        def check_binding(cls, name):
            self.assertTrue(issubclass(cls, ServiceBase))
            with patch.object(
                cls.__base__, "__init__", autospec=True, return_value=None
            ) as init:
                cls()
            init.assert_called_once()
            binding = init.call_args.kwargs
            self.assertEqual(binding["config_name"], name)
            self.assertIs(binding["client_cls"], client_type(cls))
            return binding["client_cls"]

        for name, spec in ENDPOINTS.items():
            with self.subTest(name=name):
                client = check_binding(service_type(name), name)
                self.assertEqual(
                    client.__module__,
                    f"{frontend_package(spec.family, spec.module)}.applications.client",
                )
        for listener in ServiceName:
            with self.subTest(name=listener):
                client = check_binding(console(listener), listener.value)
                self.assertTrue(
                    client.__module__.startswith(
                        "frontends.nintendo_wifi_connection.protocols."
                    )
                )

    def test_registered_protocol_clients(self):
        from importlib import import_module

        from core.contracts.listeners import ENDPOINTS
        from core.contracts.nintendo_wifi_connection.services import ServiceName
        from frontends.library.abstractions.client import ClientBase
        from frontends.library.abstractions.handler import CmdHandlerBase
        from frontends.library.abstractions.switcher import SwitcherBase
        from frontends.tests.support.console_listeners import service_type as console
        from frontends.tests.support.gateway_listeners import service_type
        from frontends.tests.support.listener_binding import client_type

        services = [service_type(name) for name in ENDPOINTS]
        services.extend(console(service) for service in ServiceName)
        modules = {}
        for service in services:
            client = client_type(service)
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
                f"{frontend_package(family, module)}.applications.switcher"
            ).Switcher
            self.assertEqual(switcher.prefix, prefix)
            self.assertIs(switcher.api, api)
            self.assertEqual(set(switcher.handlers), set(api.REQUESTS))
            for op, model in api.REQUESTS.items():
                with self.subTest(module=module, operation=op):
                    handler = switcher.handlers[op]
                    self.assertTrue(issubclass(handler, commands.OperationHandler))
                    self.assertTrue(issubclass(handler.request_type, model))
                    self.assertIsInstance(
                        vars(handler.request_type)["gs_parse"], staticmethod
                    )
                    self.assertIn("build", vars(handler.response_type))
                    self.assertIs(
                        handler.response_type.__annotations__["_result"],
                        getattr(api, op + "Result"),
                    )

    def test_payload_results_are_distinct_from_transport_replies(self):
        from importlib import import_module

        from core.contracts import gateway
        from core.contracts.nintendo_wifi_connection import http
        from frontends.tests.support.console_listeners import SERVICES as console
        from frontends.tests.support.gateway_listeners import SERVICES as gateways

        for service in [*gateways.values(), *console.values()]:
            package = service.__module__.rsplit(".", 2)[0] + ".contracts"
            responses = import_module(package + ".responses")
            results = import_module(package + ".results")
            for name, cls in vars(responses).items():
                if not isinstance(cls, type) or cls.__module__ != responses.__name__:
                    continue
                result = cls.__annotations__["_result"]
                if issubclass(result, gateway.GatewayPayload):
                    transport = gateway.Response
                elif issubclass(result, http.NintendoHttpPayload):
                    transport = http.Response
                else:
                    continue
                with self.subTest(package=package, response=name):
                    result_name = name.removesuffix("Response") + "Result"
                    self.assertEqual(result.__name__, result_name)
                    self.assertIs(result, getattr(results, result_name))
                    self.assertFalse(issubclass(result, transport))
                    self.assertFalse(issubclass(transport, result))

    def test_blaze_result_and_response_round_trip(self):
        from core.contracts import gateway
        from core.contracts.electronic_arts.blaze_redirector_results import (
            BlazeRedirectorResult,
        )
        from frontends.electronic_arts.protocols.blaze_redirector.contracts.responses import (
            BlazeRedirectorResponse,
        )

        result = BlazeRedirectorResult(
            status=503,
            body=b"\x00\xff",
            close=True,
            deliveries=[gateway.Delivery(body=b"\xff")],
            cookies=["session=abc"],
            headers={"X-Test": "ok"},
        )
        restored = BlazeRedirectorResult.model_validate_json(result.model_dump_json())
        response = BlazeRedirectorResponse(restored)
        response.build()
        assert isinstance(response.sending_buffer, gateway.Response)
        self.assertIsNot(response.sending_buffer, restored)
        self.assertEqual(response.sending_buffer.model_dump(), result.model_dump())
        response.sending_buffer.headers.clear()
        self.assertEqual(restored.headers, {"X-Test": "ok"})

    def test_frontend_contracts(self):
        from importlib import import_module
        from typing import get_type_hints

        root = Path(__file__).parents[3]
        for path in root.rglob("contracts/requests.py"):
            if "tests" in path.parts:
                continue
            package = ".".join(path.parent.relative_to(root.parent).parts)
            requests = import_module(package + ".requests")
            for name, cls in vars(requests).items():
                if not isinstance(cls, type) or cls.__module__ != requests.__name__:
                    continue
                if not issubclass(cls, BaseModel):
                    continue
                with self.subTest(package=package, request=name):
                    self.assertIs(cls.__bases__[0], getattr(requests.fnt, name))
                    self.assertEqual(cls.__bases__[1].__name__, "RequestBase")
                    self.assertIsInstance(vars(cls)["gs_parse"], staticmethod)
                    hints = get_type_hints(vars(cls)["gs_parse"].__func__)
                    self.assertIn("raw_request", hints)
                    self.assertIs(hints["return"], cls)
            responses = import_module(package + ".responses")
            results = import_module(package + ".results")
            for name, cls in vars(responses).items():
                if not isinstance(cls, type) or cls.__module__ != responses.__name__:
                    continue
                with self.subTest(package=package, response=name):
                    result = cls.__annotations__["_result"]
                    self.assertTrue(result.__module__.startswith("core.contracts."))
                    self.assertIn(result, vars(results).values())
                    self.assertIs(get_type_hints(cls.__init__)["result"], result)
                    self.assertTrue(callable(cls.build))
