from backends.library.abstractions.contracts import DataResponse
from core.contracts.gamespy.brigades_results import BrigadesResult


class BrigadesResponse(DataResponse):
    result: BrigadesResult
