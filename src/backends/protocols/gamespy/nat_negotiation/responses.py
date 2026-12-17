# region Response
from backends.library.abstractions.contracts import DataResponse
from core.contracts.nat_negotiation.results import ConnectResult


class ConnectResponse(DataResponse):
    result: ConnectResult
