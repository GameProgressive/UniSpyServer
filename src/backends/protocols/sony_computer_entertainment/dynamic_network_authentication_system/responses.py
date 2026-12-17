from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment.dynamic_network_authentication_system import (
    Result as DNASResult,
)


class DNASResponse(DataResponse):
    result: DNASResult
