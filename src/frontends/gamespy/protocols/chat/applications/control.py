from core.contracts.chat.results import ControlResult

from ..abstractions.contracts import SERVER_DOMAIN, RequestBase, ResponseBase
from ..abstractions.handler import CmdHandlerBase
from ..aggregates.enums import CommandName
from ..contracts.modes import encode_properties, parse_properties


class ControlResponse(ResponseBase):
    _result: ControlResult

    def build(self):
        lines = []
        for reply in self._result.replies:
            target = f" {reply.recipient}" if reply.recipient else ""
            command = str(reply.code) if reply.code else "PRIVMSG"
            text = reply.message if reply.code else ":" + reply.message
            if reply.properties is not None:
                text += " " + encode_properties(reply.properties)
            lines.append(f":{SERVER_DOMAIN} {command}{target} {text}\r\n")
        self.sending_buffer = "".join(lines)


class ControlHandler(CmdHandlerBase):
    _request: RequestBase
    _result: ControlResult
    _response: ControlResponse

    def _prepare_data(self):
        super()._prepare_data()
        info = self._client.info
        if self._request.command_name in (
            CommandName.SETCHANPROPS,
            CommandName.SETUSERMODE,
        ):
            body = self._temp_data["data"]
            irc = body["irc"]
            args = irc["params"][1:] + ([irc["trailing"]] if irc["trailing"] else [])
            body["properties"] = parse_properties(
                " ".join(args), self._request.command_name == CommandName.SETUSERMODE
            ).model_dump(mode="json")
            irc["params"] = irc["params"][:1]
            irc["trailing"] = ""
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
