from backends.library.abstractions.contracts import DataResponse
from core.contracts.electronic_arts.crysis_2_results import Crysis2Result


class Crysis2Response(DataResponse):
    result: Crysis2Result
