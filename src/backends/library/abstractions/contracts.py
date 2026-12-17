from pydantic import BaseModel, ConfigDict, model_validator

import core.contracts.base as core
import core.contracts.nintendo_wifi_connection.http as dwc
import core.contracts.gateway as gateway


class RequestBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    info: core.ClientInfo
    data: BaseModel

    @model_validator(mode="after")
    def _bind_peer(self):
        # Socket metadata comes exclusively from ClientInfo.
        packet = self.data
        if isinstance(packet, (gateway.Request, dwc.Request)):
            if {"client_ip", "client_port"} & packet.model_fields_set:
                raise ValueError("Put peer information in info")
            # Work on a copy so callers can reuse a parsed command.
            packet = packet.model_copy()
            self.data = packet
            packet.client_ip = self.info.client_ip
            if isinstance(packet, gateway.Request):
                packet.client_port = self.info.client_port
            packet.model_fields_set.difference_update(("client_ip", "client_port"))
        return self


class Response(BaseModel):
    message: str


class OKResponse(Response):
    message: str = "ok"


class DataResponse(OKResponse):
    result: BaseModel
    pass


class ErrorResponse(Response):
    exception_name: str
    exception_data: dict | None = None
    pass


RESPONSES_DEF: dict = {
    400: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
    450: {"model": ErrorResponse},
}
"""Dict type is using to compatible with language checking"""
