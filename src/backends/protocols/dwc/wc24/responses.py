from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as WiiConnect24Result


class WiiConnect24Response(DataResponse):
    result: WiiConnect24Result
