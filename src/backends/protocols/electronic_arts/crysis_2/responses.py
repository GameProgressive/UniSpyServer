from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as Crysis2Result


class Crysis2Response(DataResponse):
    result: Crysis2Result
