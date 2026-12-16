import core.contracts.dwc.http as http
import core.contracts.web_command as web_command


class MKWRaceRequest(http.Request):
    command: web_command.WebCommand
