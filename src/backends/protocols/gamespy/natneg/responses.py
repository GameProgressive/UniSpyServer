# region Response
from backends.library.abstractions.contracts import DataResponse
from core.contracts.natneg.results import ConnectResult


class ConnectResponse(DataResponse):
    result: ConnectResult
