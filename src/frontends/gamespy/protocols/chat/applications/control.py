from ..abstractions.handler import CmdHandlerBase
from ..aggregates.enums import CommandName
from ..contracts.requests import ControlRequest
from ..contracts.responses import ControlResponse
from ..contracts.results import ControlResult


class ControlHandler(CmdHandlerBase):
    _request: ControlRequest
    _result: ControlResult
    _response: ControlResponse

    def _prepare_data(self):
        super()._prepare_data()
        info = self._client.info
        if self._request.command_name == CommandName.OPER:
            info.operator_id = None
        self._temp_data["data"].update(
            profile_id=info.login_profile_id, operator_id=info.operator_id
        )

    def _response_construct(self):
        result = self._result
        if result.operator_id:
            self._client.info.operator_id = result.operator_id
        if result.registered_nick:
            self._client.info.uniquenick = result.registered_nick
        if result.kill_event:
            self._client.websocket_message_callback(result.kill_event)
        if result.replies:
            super()._response_construct()
