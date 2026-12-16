import core.contracts.chat.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.chat.base import SERVER_DOMAIN as SERVER_DOMAIN
from core.contracts.chat.base import ChatChannelCaches as ChatChannelCaches
from core.contracts.chat.base import IrcParam as IrcParam
from core.contracts.chat.base import ResultBase as ResultBase


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | lib.HttpData) -> "RequestBase":
        if not isinstance(raw_request, str):
            raise ValueError("Expected an IRC line")
        # at most 2 colon character
        # we do not sure about all command
        # so i block this code here
        data = lib.RequestBase.gs_parse(raw_request)
        raw = raw_request.replace("\r", "").replace("\n", "").strip()

        if not raw:
            raise ValueError("IRC request cannot be empty")

        prefix = ""
        message = ""

        # IRC format：
        # [:prefix] COMMAND [params] [:message]
        if raw.startswith(":"):
            prefix_end = raw.find(" ")

            if prefix_end == -1:
                raise ValueError(f"IRC request is invalid: {raw}")

            prefix = raw[1:prefix_end]
            raw = raw[prefix_end:].lstrip()

        # trailing message only get the first :
        if " :" in raw:
            command_part, message = raw.split(" :", 1)
        elif raw.startswith(":"):
            command_part = ""
            message = raw[1:]
        else:
            command_part = raw

        rest_data = command_part.split()

        if not data:
            raise ValueError(f"IRC request is invalid: {raw_request}")

        command = rest_data[0]
        params = rest_data[1:]
        irc = IrcParam(
            prefix=prefix,
            command=command,
            params=params,
            trailing=message,
        )
        data.command_name = irc.command
        data = RequestBase(**data.model_dump(), irc=irc)
        return data


class ResponseBase(lib.ResponseBase):
    sending_buffer: str
    _result: ResultBase

    def __init__(self, result: ResultBase) -> None:
        super().__init__(result)
        if result is not None:
            assert issubclass(type(result), ResultBase)

    @staticmethod
    def build_irc_user_prefix(nick_name: str, user_name: str):
        return f"{nick_name}!{user_name}@{SERVER_DOMAIN}"
