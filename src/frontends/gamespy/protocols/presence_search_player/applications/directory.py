from ..abstractions.handler import CmdHandlerBase
from ..contracts.requests import PMatchRequest, ProfileListRequest
from ..contracts.responses import PMatchResponse, ProfileListResponse
from ..contracts.results import DirectoryResult


class PMatchHandler(CmdHandlerBase):
    _request: PMatchRequest
    _result: DirectoryResult
    _response: PMatchResponse


class ProfileListHandler(CmdHandlerBase):
    _request: ProfileListRequest
    _result: DirectoryResult
    _response: ProfileListResponse
