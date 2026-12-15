from pydantic import BaseModel, ConfigDict

import core.contracts.base as core


class RequestBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    info: core.ClientInfo
    data: core.RequestBase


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
