import core.contracts.web_command as web_command

from . import http as http


class DLS1Request(http.FlatRequest, web_command.WebCommand):
    envelope_lookup: bool = False
