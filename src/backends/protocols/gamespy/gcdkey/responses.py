from backends.library.abstractions.contracts import DataResponse
from core.contracts.gcdkey.results import ExpireResult as ExpireResult
from core.contracts.gcdkey.results import PacketResult


class PacketResponse(DataResponse):
    result: PacketResult


class ExpireResponse(DataResponse):
    result: ExpireResult
