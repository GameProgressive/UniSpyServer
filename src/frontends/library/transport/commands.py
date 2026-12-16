"""Typed request, result and response lifecycle for injected REST transports."""

from typing import ClassVar

from pydantic import BaseModel


class RequestBase:
    model: ClassVar[type[BaseModel]]

    def __init__(self, data: BaseModel):
        self.data = data

    @classmethod
    def gs_parse(cls, value):
        return cls(cls.model.model_validate(value, from_attributes=True))


class ResponseBase:
    model: ClassVar[type[BaseModel]]

    def __init__(self, result: BaseModel):
        self._result = result

    def build(self):
        return self._result


class CmdHandlerBase:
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
        if cls.response_type.model is not cls.result_type:
            raise TypeError(f"Response and result disagree for {cls.__name__}")

    def __init__(self, send):
        self.send = send

    def _response_construct(self, raw):
        self._result = self.result_type.model_validate(raw)
        self._response = self.response_type(self._result)
        return self._response.build()

    def handle(self, path, fields):
        self._request = self.request_type.gs_parse(fields)
        raw = self.send(
            path, self._request.data.model_dump(mode="json", exclude_unset=True)
        )
        return self._response_construct(raw)


class OperationHandler(CmdHandlerBase):
    """One typed RPC per decoded operation. Never retry a mutation."""

    def dispatch(self, operation, name, packet, command, prefix):
        self._request = self.request_type.gs_parse(
            command.model_copy(update={"operation": operation})
        )
        envelope = packet.model_dump(mode="json", exclude={"body"})
        envelope.update(listener=name, data=self._request.data.model_dump(mode="json"))
        raw = self.send(f"{prefix}/{operation}Handler", envelope)
        if raw.get("operation") != operation:
            raise ValueError("Unexpected command response")
        result = self._response_construct(raw)
        return result.model_dump(exclude={"operation"})
