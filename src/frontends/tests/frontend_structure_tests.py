import ast
from pathlib import Path
from unittest import TestCase

from pydantic import BaseModel

from frontends.library.transport import commands


class StructureTests(TestCase):
    def test_reference(self):
        root = Path(__file__).parents[1] / "gamespy/protocols/presence_search_player"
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

        class Echo(commands.CmdHandlerBase):
            request_type = Request
            response_type = Response

        self.assertEqual(
            Echo(lambda path, data: data).handle("/echo", {"value": "42"}),
            Packet(value=42),
        )
