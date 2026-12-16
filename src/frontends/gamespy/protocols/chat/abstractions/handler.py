from typing import cast

import core.contracts.chat.channel as shared
import frontends.gamespy.library.abstractions.handler as lib
from core.contracts.chat.channel import (
    ChannelMessageResultBase as ChannelMessageResultBase,
)
from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_data import HttpData
from frontends.library.network.envelope import client_body

from ..aggregates.enums import MessageType
from ..aggregates.exceptions import (
    EXCEPTIONS,
    ChatException,
    IrcChannelException,
    IRCException,
    TooManyChannelsException,
)
from ..applications.client import Client
from .contracts import (
    ChatChannelCaches,
    RequestBase,
    ResponseBase,
    ResultBase,
)


class CmdHandlerBase(lib.CmdHandlerBase):
    _client: Client
    _request: RequestBase
    _result: ResultBase

    def __init__(self, client: ClientBase, request: RequestBase):
        self._exceptions_mapping = EXCEPTIONS
        super().__init__(client, request)
        assert issubclass(type(request), RequestBase)

    def _handle_exception(self, ex: Exception) -> None:
        if isinstance(ex, (IrcChannelException, TooManyChannelsException)):
            ex.recipient = self._client.info.nick_name or "*"
        t_ex = type(ex)
        if t_ex is IRCException:
            ex = cast(IRCException, ex)
            self._client.connection.send(ex.message.encode())
        super()._handle_exception(ex)


class PostLoginHandlerBase(CmdHandlerBase):
    pass


class ChannelRequestBase(shared.ChannelRequestBase, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ChannelRequestBase":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = RequestBase.gs_parse(raw_request)
        if len(data.irc.params) < 1:
            raise ChatException("Channel name is missing.")
        channel_name = data.irc.params[0]
        data = ChannelRequestBase(**data.model_dump(), channel_name=channel_name)
        return data


class ChannelResponseBase(ResponseBase):
    def __init__(self, result: ResultBase) -> None:
        assert isinstance(result, ResultBase)
        super().__init__(result)

    @staticmethod
    def build_value_str(keys: list, kv: dict) -> str:
        v_str = ""
        for k in keys:
            v_str += "\\"
            if k in kv:
                v_str += kv[k]
        return v_str

    @staticmethod
    def build_key_value_str(kv: dict) -> str:
        kv_str = ""
        for k, v in kv.items():
            kv_str += f"\\{k}\\{v}"
        return kv_str


class ChannelHandlerBase(PostLoginHandlerBase):
    _request: shared.ChannelRequestBase
    _response: ResponseBase
    _result: ResultBase
    _channel: ChatChannelCaches
    _is_broadcast: bool

    def __init__(self, client: ClientBase, request: RequestBase):
        super().__init__(client, request)
        """
        we handle message broadcasting in backend api
        client -> frontends -> backends -> backends_api -> websocket broadcast. -> frontends.client.brocker.receive -> clients
        """
        self._is_broadcast = False
        self._is_except_sender = False

    def _response_send(self) -> None:
        if self._is_broadcast:
            self._broadcast()
        else:
            super()._response_send()

    def _broadcast(self) -> None:
        self._response.build()
        # send message to backend
        from ..applications.messages import (
            ChannelMessage,
            WebsocketMessage,
        )

        message = WebsocketMessage(
            sender_server_id=self._client.server_config.server_id,
            message=ChannelMessage(
                target_name=self._request.channel_name,
                message=self._response.sending_buffer,
                exclude_endpoint=(
                    self._client.connection.ip_endpoint
                    if self._is_except_sender
                    else None
                ),
            ),
        )
        resp = backend.post(
            f"{CONFIG.frontend.backend.http_url}/GameSpy/{self._client.server_config.server_name}/MessageBroadcast",
            json=client_body(self._client.connection, message.model_dump(mode="json")),
        )
        self._client.log_network_upload(message.model_dump_json())
        if resp.status_code != 200:
            raise ChatException("Message broadcast failed")


class ChannelMessageRequestBase(shared.ChannelMessageRequestBase, ChannelRequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "ChannelMessageRequestBase":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        data = ChannelRequestBase.gs_parse(raw_request)
        message = data.irc.trailing
        if "#" in data.channel_name:
            target_name = data.channel_name
            msg_type = MessageType.CHANNEL_MESSAGE
        else:
            if len(data.irc.params) < 1:
                raise ChatException("cmd params is invalid")

            msg_type = MessageType.USER_MESSAGE
            target_name = data.irc.params[0]
        data = ChannelMessageRequestBase(
            **data.model_dump(), type=msg_type, target_name=target_name, message=message
        )
        return data


class ChannelMessageHandlerBase(ChannelHandlerBase):
    _request: shared.ChannelMessageRequestBase
    _result: ChannelMessageResultBase

    def __init__(self, client: Client, request: RequestBase):
        assert isinstance(request, shared.ChannelMessageRequestBase)
        super().__init__(client, request)
        self._is_broadcast = True
        self._is_except_sender = True
