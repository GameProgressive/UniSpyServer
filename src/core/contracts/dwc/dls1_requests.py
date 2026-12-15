from core.contracts.dwc.http import Request
from core.contracts.web_command import WebCommand


class DLS1Request(Request):
    command: WebCommand
