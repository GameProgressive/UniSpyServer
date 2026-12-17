from backends.library.abstractions.contracts import DataResponse
from core.contracts.cdkey.results import ExpireResult as ExpireResult
from core.contracts.cdkey.results import PacketResult


class PacketResponse(DataResponse):
    result: PacketResult


class ExpireResponse(DataResponse):
    result: ExpireResult
