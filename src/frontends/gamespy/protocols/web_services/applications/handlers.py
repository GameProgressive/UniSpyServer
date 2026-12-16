from frontends.gamespy.protocols.web_services.abstractions.handler import CmdHandlerBase

from ..contracts.requests import SubmissionRequest
from ..contracts.responses import SubmissionResponse
from ..contracts.results import SubmissionResult


class SubmissionHandler(CmdHandlerBase):
    _result: SubmissionResult
    _response: SubmissionResponse

    _request: SubmissionRequest
