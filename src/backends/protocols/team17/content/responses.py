from backends.library.abstractions.contracts import DataResponse
from core.contracts.team17.content_results import Team17Result


class Team17Response(DataResponse):
    result: Team17Result
