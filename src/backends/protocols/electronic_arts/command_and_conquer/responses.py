from backends.library.abstractions.contracts import DataResponse
from core.contracts.electronic_arts.command_and_conquer_results import CNCOnlineResult


class CNCOnlineResponse(DataResponse):
    result: CNCOnlineResult
