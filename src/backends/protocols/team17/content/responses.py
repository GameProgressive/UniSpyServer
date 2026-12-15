from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as Team17Result


class Team17Response(DataResponse):
    result: Team17Result
