"""Select binary transfers and statistics before SOAP decoding or logging."""

from frontends.gamespy.protocols.game_status.applications.web import serve_statistics
from frontends.library.transport.local import LocalHandler, LocalSwitcher

from .sake_files import handle_file


class StatisticsHandler(LocalHandler):
    def execute(self, request):
        return serve_statistics(request)


class FileHandler(LocalHandler):
    def execute(self, request):
        return handle_file(request)


class HttpSwitcher(LocalSwitcher):
    def __init__(self, client, request):
        super().__init__(client, request.command)
        self.request = request

    def _process_raw_request(self) -> bool:
        return bool(
            self.run(StatisticsHandler, self.request)
            or self.run(FileHandler, self.request)
        )
