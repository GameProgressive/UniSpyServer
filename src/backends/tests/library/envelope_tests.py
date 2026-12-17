import ast
from importlib import import_module
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backends.library.abstractions.contracts import (
    DataResponse,
    OKResponse,
    RequestBase,
)
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.chat import data
from backends.protocols.gamespy.chat.handlers import GetChannelKeyHandler
from backends.protocols.gamespy.chat.requests import GetChannelKeyRequest
from backends.protocols.gamespy.chat.responses import GetChannelKeyResponse
from backends.routers.gamespy import chat, web_services
from core.contracts.chat.results import GetChannelKeyResult


class EnvelopeTests(TestCase):
    def test_protocol_envelopes(self):
        root = Path(__file__).parents[2]
        for layer in ("protocols", "services"):
            for path in (root / layer).rglob("*.py"):
                tree = ast.parse(path.read_bytes())
                for node in tree.body:
                    if not isinstance(node, ast.ClassDef):
                        continue
                    bases = [ast.unparse(base).split(".")[-1] for base in node.bases]
                    if not any(
                        b.endswith(("RequestBase", "DataResponse", "OKResponse"))
                        for b in bases
                    ):
                        continue
                    module = import_module(
                        ".".join(path.relative_to(root.parent).with_suffix("").parts)
                    )
                    cls = getattr(module, node.name)
                    with self.subTest(envelope=cls):
                        if issubclass(cls, RequestBase):
                            self.assertEqual(path.name, "requests.py")
                            self.assertIn("data", cls.__annotations__)
                            self.assertIn("info", cls.model_fields)
                        elif issubclass(cls, DataResponse):
                            self.assertEqual(path.name, "responses.py")
                            result = cls.model_fields["result"].annotation
                            self.assertTrue(
                                result.__module__.startswith("core.contracts.")
                            )
                        elif issubclass(cls, OKResponse):
                            self.assertNotIn("result", cls.model_fields)

    def test_reply_handlers(self):
        root = Path(__file__).parents[2]
        for path in (root / "protocols").rglob("*.py"):
            if path.name not in {
                "handlers.py",
                "directory.py",
                "social.py",
                "control.py",
            }:
                continue
            module = import_module(
                ".".join(path.relative_to(root.parent).with_suffix("").parts)
            )
            for cls in vars(module).values():
                if (
                    not isinstance(cls, type)
                    or cls.__module__ != module.__name__
                    or not issubclass(cls, HandlerBase)
                ):
                    continue
                annotations = vars(cls).get("__annotations__", {})
                response = annotations.get("response")
                if response is None:
                    # Abstract handlers may declare a request without a reply.
                    self.assertNotIn("_result", annotations, cls.__qualname__)
                    continue
                if response is DataResponse:
                    continue
                with self.subTest(handler=cls):
                    self.assertTrue(issubclass(annotations["_request"], RequestBase))
                    self.assertTrue(issubclass(response, OKResponse))
                    result = response.model_fields.get("result")
                    self.assertIs(
                        annotations["_result"], result.annotation if result else None
                    )

    def test_channel_key_reply(self):
        app = FastAPI()
        app.include_router(chat.router)
        route = next(
            r
            for r in chat.router.routes
            if isinstance(r, APIRoute) and r.path.endswith("/GetChannelKeyHandler")
        )
        self.assertIs(route.response_model, GetChannelKeyResponse)
        payload = {
            "info": {
                "server_id": str(uuid4()),
                "client_ip": "127.0.0.1",
                "client_port": 1234,
            },
            "data": {
                "raw_request": "",
                "command_name": "GETCHANKEY",
                "channel_name": "#test",
                "irc": {"prefix": "", "command": "GETCHANKEY", "trailing": ""},
                "cookie": "42",
                "keys": ["map"],
            },
        }
        handler = GetChannelKeyHandler(GetChannelKeyRequest.model_validate(payload))
        with (
            patch.object(
                data,
                "get_user_cache_by_ip",
                return_value=Mock(nick_name="nick", user_name="user"),
            ),
            patch.object(
                data,
                "get_channel_by_name",
                return_value=Mock(key_values={"map": "arena"}),
            ),
            patch.object(
                data, "get_channel_user_cache_by_nick_name", return_value=Mock()
            ),
        ):
            handler.handle_in_session(Mock(spec=Session))
        self.assertIs(type(handler.response), GetChannelKeyResponse)
        self.assertIs(type(handler.response.result), GetChannelKeyResult)
        self.assertEqual(handler.response.result.key_values, {"map": "arena"})
        self.assertEqual(handler.response.result.cookie, "42")
        del payload["data"]["cookie"]
        self.assertEqual(
            TestClient(app).post(route.path, json=payload).status_code, 422
        )

    def test_submission_returns_structured_result(self):
        app = FastAPI()
        app.include_router(web_services.router)
        route = next(
            r
            for r in web_services.router.routes
            if isinstance(r, APIRoute) and r.path.endswith("/SubmissionHandler")
        )
        payload = {
            "info": {
                "server_id": str(uuid4()),
                "client_ip": "127.0.0.1",
                "client_port": 1234,
            },
            "data": {
                "raw_request": {"path": "/", "headers": {}, "body": ""},
                "command_name": "CreateSession",
                "request_dict": {},
            },
        }
        with (
            patch(
                "backends.library.abstractions.handler_base.get_engine",
                return_value=None,
            ),
            patch(
                "backends.protocols.gamespy.web_services.handlers.submit",
                return_value={"result": 0},
            ) as submit,
        ):
            reply = TestClient(app).post(route.path, json=payload)
        self.assertEqual(
            reply.json(),
            {
                "result": {
                    "action": "CreateSession",
                    "competition": False,
                    "body": {"result": 0},
                }
            },
        )
        self.assertIsInstance(submit.call_args.args[1], Session)
