from backends.library.abstractions.contracts import DataResponse
from core.contracts.gcdkey.results import PacketResult


class PacketResponse(DataResponse):
    result: PacketResult


import core.contracts.base as core
from backends.library.abstractions.contracts import DataResponse
from core.contracts.gcdkey.results import Reply


class ExpireResult(core.ResultBase):
    replies: list[Reply]


class ExpireResponse(DataResponse):
    result: ExpireResult
