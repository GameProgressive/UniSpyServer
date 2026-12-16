"""Typed command lifecycle for listeners that may produce multiple backend calls."""

from typing import ClassVar

from pydantic import BaseModel


class RequestBase:
    model: ClassVar[type[BaseModel]]

    @classmethod
    def gs_parse(cls, value):
        return cls.model.model_validate(value, from_attributes=True)


class ResponseBase:
    model: ClassVar[type[BaseModel]]

    @classmethod
    def build(cls, value):
        return cls.model.model_validate(value)


class CmdHandlerBase:
    request_type: ClassVar[type[RequestBase]]
    response_type: ClassVar[type[ResponseBase]]

    def __init__(self, send):
        self.send = send

    def handle(self, path, fields):
        self._request = self.request_type.gs_parse(fields)
        self._result = self.send(
            path, self._request.model_dump(mode="json", exclude_unset=True)
        )
        self._response = self.response_type.build(self._result)
        return self._response


class OperationHandler(CmdHandlerBase):
    """One typed RPC per decoded operation. Never retry a mutation."""

    def dispatch(self, operation, name, packet, command, prefix):
        self._request = self.request_type.gs_parse(
            command.model_copy(update={"operation": operation})
        )
        envelope = packet.model_dump(mode="json", exclude={"body"})
        envelope.update(listener=name, data=self._request.model_dump(mode="json"))
        result = self.send(f"{prefix}/{operation}Handler", envelope)
        if result.get("operation") != operation:
            raise ValueError("Unexpected command response")
        self._result = self.response_type.build(result)
        return self._result.model_dump(exclude={"operation"})
