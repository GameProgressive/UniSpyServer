"""Exercise a production handler with a caller-owned rollback transaction."""

from uuid import uuid4

from core.configs import CONFIG
from core.contracts.gateway import Request
from core.contracts.listeners import ENDPOINTS
from core.service_names import protocol_id
from frontends.library.network.envelope import bind_sender


def in_session(handler_type, request_type):
    from typing import Any

    def run(db, request) -> Any:
        from core.contracts.nintendo_wifi_connection.services import ServiceName
        from frontends.tests.support.replay import ADAPTERS, adapted
        from frontends.tests.support.replay import console as dispatch

        service = {
            "terminal": ServiceName.GEN4
            if request.path == "/gen4"
            else ServiceName.GEN5,
            "gts": ServiceName.GTS,
            "wc24": ServiceName.WC24,
            "wapp": ServiceName.WAPP,
            "gamesync": ServiceName.GAMESYNC,
            "mkw": ServiceName.MKW,
            "dls1": ServiceName.DLS1,
            "nas": ServiceName.NAS,
            "gamestats2": ServiceName.STATS,
            "plaza": ServiceName.PLAZA,
            "vldt": ServiceName.VLDT,
        }.get(protocol_id("dwc", request_type.__module__.split(".")[-2]))
        if service:

            def post(path, envelope):
                handler = handler_type(request_type.model_validate(envelope))
                handler.handle_in_session(db)
                return handler.response.result

            return dispatch(
                service, request, bind_sender(post, uuid4(), request.client_ip, 1024)
            )
        payload_type = request_type.model_fields["data"].annotation
        listener = payload_type.model_fields.get("listener")
        if listener and listener.default in ADAPTERS:
            from types import SimpleNamespace

            packet = SimpleNamespace(
                **request.model_dump(),
                client_ip=request.client_ip,
                client_port=request.client_port,
                listener=listener.default,
            )
            _metadata(packet, request)
            name = vars(packet).pop("listener")

            def send(path, envelope):
                handler = handler_type(request_type.model_validate(envelope))
                handler.handle_in_session(db)
                return handler.response.result.model_dump(mode="json")

            return adapted(
                name,
                Request.model_validate(vars(packet)),
                bind_sender(
                    send, uuid4(), packet.client_ip, packet.client_port or 1024
                ),
            )
        packet = payload_type.model_validate(request, from_attributes=True)
        if isinstance(request, Request):
            _metadata(packet, request)
        packet = bind_sender(
            lambda path, fields: request_type.model_validate(fields),
            uuid4(),
            packet.client_ip,
            getattr(packet, "client_port", 0) or 1024,
        )("", packet.model_dump(mode="json"))
        handler = handler_type(packet)
        handler.handle_in_session(db)
        return handler.response.result

    return run


def _metadata(packet, request):
    # Supply metadata ordinarily set by the frontend socket.
    module = ENDPOINTS[packet.listener].module
    for name, spec in ENDPOINTS.items():
        if spec.module != module:
            continue
        if request.method == "UDP" and spec.transport != "udp":
            continue
        if request.method in (
            "OPEN",
            "TCP",
            "TICK",
            "CLOSE",
        ) and spec.transport in ("udp", "http"):
            continue
        if (
            request.method
            in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
            and spec.transport != "http"
        ):
            continue
        if spec.transport != "http" and request.path not in ("/", spec.path):
            continue
        packet.listener = name
        if spec.transport != "http":
            packet.path = spec.path
            packet.client_port = request.client_port or 30000
            packet.server_port = (
                request.server_port or CONFIG.servers[name].listening_port
            )
            if spec.transport != "udp":
                packet.connection_id = request.connection_id or "test-connection"
        break


def commands_in_session(listener, handlers):
    from types import SimpleNamespace

    from frontends.tests.support.command_contracts import SERVICES
    from frontends.tests.support.replay import dispatch

    prefix, _ = SERVICES[ENDPOINTS[listener].module]
    endpoints = {f"{prefix}/{h.__name__}": h for h in handlers}

    def run(db, request):
        def send(path, envelope):
            cls = endpoints[path]
            handler = cls(cls.__annotations__["_request"].model_validate(envelope))
            handler.handle_in_session(db)
            return handler.response.result.model_dump(mode="json")

        packet = SimpleNamespace(
            **request.model_dump(),
            client_ip=request.client_ip,
            client_port=request.client_port,
            listener=listener,
        )
        _metadata(packet, request)
        name = vars(packet).pop("listener")
        return dispatch(
            name,
            Request.model_validate(vars(packet)),
            bind_sender(send, uuid4(), packet.client_ip, packet.client_port or 1024),
            channels=db.info.setdefault("medius", {}),
        )

    return run
