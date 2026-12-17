from frontends.gamespy.protocols.game_status.applications.web import serve_statistics
from frontends.library.transport.local import LocalHandler

from ..abstractions.handler import CmdHandlerBase
from ..contracts.requests import SubmissionRequest
from ..contracts.responses import SubmissionResponse
from ..contracts.results import SubmissionResult
from .sake_files import handle_file


class SubmissionHandler(CmdHandlerBase):
    _result: SubmissionResult
    _response: SubmissionResponse

    _request: SubmissionRequest


class StatisticsHandler(LocalHandler):
    def execute(self, request):
        return serve_statistics(request)


class FileHandler(LocalHandler):
    def execute(self, request):
        return handle_file(request)
