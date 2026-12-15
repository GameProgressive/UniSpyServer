from backends.library.abstractions.contracts import DataResponse
from core.contracts.gcdkey.results import PacketResult


class PacketResponse(DataResponse):
    result: PacketResult


from backends.library.abstractions.contracts import DataResponse
from core.contracts.base import ResultBase
from core.contracts.gcdkey.results import Reply


class ExpireResult(ResultBase):
    replies: list[Reply]


class ExpireResponse(DataResponse):
    result: ExpireResult
