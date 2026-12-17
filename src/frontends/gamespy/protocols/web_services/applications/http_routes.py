"""Select binary transfers and statistics before SOAP decoding or logging."""

from frontends.library.transport.local import LocalSwitcher

from .handlers import FileHandler, StatisticsHandler


class HttpSwitcher(LocalSwitcher):
    def __init__(self, client, request):
        super().__init__(client, request.command)
        self.request = request

    def _process_raw_request(self) -> bool:
        return bool(
            self.run(StatisticsHandler, self.request)
            or self.run(FileHandler, self.request)
        )
