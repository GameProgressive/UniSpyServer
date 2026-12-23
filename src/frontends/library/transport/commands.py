"""Typed request, result and response lifecycle for injected REST transports."""

from typing import ClassVar

from pydantic import BaseModel, RootModel

from ..abstractions.handler import CmdHandlerBase


class RequestBase:
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> BaseModel:
        # Codecs supply either an envelope or an already decoded command.
        # Keep Python bytes intact until the validated REST request is serialized.
        return RootModel[dict](dict(raw_request))


class ResponseBase:
    sending_buffer: BaseModel

    def __init__(self, result: BaseModel):
        self._result = result

    def build(self) -> None:
        raise NotImplementedError


class PacketHandler(CmdHandlerBase):
    _request: BaseModel
    _result: BaseModel
    _response: ResponseBase
    request_type: ClassVar[type[RequestBase]]
    response_type: ClassVar[type[ResponseBase]]
    result_type: ClassVar[type[BaseModel]]

    def __init_subclass__(cls):
        super().__init_subclass__()
        # As in GameSpy, only annotations on the concrete handler bind a command.
        fields = vars(cls).get("__annotations__", {})
        if "_request" not in fields:
            return
        cls.request_type = fields["_request"]
        cls.result_type = fields["_result"]
        cls.response_type = fields["_response"]
        if cls.response_type.__annotations__["_result"] is not cls.result_type:
            raise TypeError(f"Response and result disagree for {cls.__name__}")

    def __init__(self, client, send):
        self._client = client
        self.send = send

    def dispatch(self, path, fields):
        return self.execute(path, fields)

    def _collect_only(self) -> bool:
        # Packet codecs must always return a response to the socket owner.
        return False

    def _data_operate(self):
        raw = self.send(self.path, self.fields)
        if self.operation is not None and raw.get("operation") != self.operation:
            raise ValueError("Unexpected command response")
        if isinstance(raw, BaseModel) and not isinstance(raw, self.result_type):
            raw = raw.model_dump()
        self._result = self.result_type.model_validate(raw)

    def _response_construct(self):
        self._response = self.response_type(self._result)
        if hasattr(self._request, "debug_request"):
            self._response._request = self._request

    def _response_send(self):
        # The codec batches the results before the connection writes one frame.
        self._response.build()
        self.reply = self._response.sending_buffer

    def _handle_exception(self, ex):
        raise ex

    def execute(self, path, fields):
        self._request = self.request_type.gs_parse(fields)
        self.path = path
        self.operation = None
        snapshot = getattr(self._request, "debug_request", None)
        if snapshot is not None:
            from .xml import capture_headers

            capture_headers(snapshot, self._client)
        self.fields = self._request.model_dump(mode="json", exclude_unset=True)
        self.handle()
        return self.reply


class OperationHandler(PacketHandler):
    """One typed REST per decoded operation. Never retry a mutation."""

    def dispatch_operation(self, operation, name, packet, command, prefix):
        self._request = self.request_type.gs_parse(
            command.model_copy(update={"operation": operation})
        )
        self.fields = packet.model_dump(mode="json", exclude={"body"})
        self.fields["listener"] = name
        self.fields.update(self._request.model_dump(mode="json", exclude={"headers"}))
        self.path = f"{prefix}/{operation}Handler"
        self.operation = operation
        self.handle()
        return self.reply.model_dump(exclude={"operation", "grant_envelope"})
