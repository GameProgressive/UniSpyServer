from socket import inet_ntoa

import core.contracts.server_browser.v2.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.server_browser.v2.base import (
    QUERY_REPORT_DEFAULT_PORT as QUERY_REPORT_DEFAULT_PORT,
)
from core.contracts.server_browser.v2.base import AdHocResultBase as AdHocResultBase
from core.contracts.server_browser.v2.base import ResultBase as ResultBase
from core.contracts.server_browser.v2.base import (
    ServerListUpdateOptionResultBase as ServerListUpdateOptionResultBase,
)
from frontends.gamespy.library.extentions.bytes_extentions import ip_to_4_bytes
from frontends.gamespy.library.extentions.encoding import get_bytes
from frontends.gamespy.protocols.server_browser.v2.aggregations.encryption import (
    SERVER_CHALLENGE,
)
from frontends.gamespy.protocols.server_browser.v2.aggregations.enums import (
    DataKeyType,
)
from frontends.gamespy.protocols.server_browser.v2.aggregations.string_flags import (
    STRING_SPLITER,
)


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["request_length"] = int.from_bytes(
            raw_request[:2], byteorder="little"
        )
        data_dict["command_name"] = int(raw_request[2])

        data = RequestBase(**data_dict)
        return data


class ResponseBase(lib.ResponseBase):
    _result: ResultBase
    sending_buffer: bytes

    def __init__(self, result: ResultBase) -> None:
        assert issubclass(type(result), ResultBase)
        super().__init__(result)


class ServerListUpdateOptionRequestBase(
    shared.ServerListUpdateOptionRequestBase, RequestBase
):
    pass


class ServerListUpdateOptionResponseBase(ResponseBase):
    _result: ServerListUpdateOptionResultBase
    _buffer: bytearray

    def __init__(
        self,
        result: ServerListUpdateOptionResultBase,
    ) -> None:
        assert issubclass(type(result), ServerListUpdateOptionResultBase)
        super().__init__(result)
        self._buffer = bytearray()

    def build(self) -> None:
        crypt_header = self.build_crypt_header()
        self._buffer.extend(crypt_header)
        self._buffer.extend(ip_to_4_bytes(self._result.client_remote_ip))
        self._buffer.extend(QUERY_REPORT_DEFAULT_PORT.to_bytes(2))
        assert len(self._buffer) == 20

    def build_crypt_header(self) -> bytearray:
        # cryptHeader have 14 bytes, when we encrypt data we need skip the first 14 bytes
        crypt_header = bytearray()
        crypt_header.append(2 ^ 0xEC)
        crypt_header.extend([0, 0])  # message length?
        crypt_header.append(len(SERVER_CHALLENGE) ^ 0xEA)
        crypt_header.extend(get_bytes(SERVER_CHALLENGE))
        assert len(crypt_header) == 14
        return crypt_header

    def build_server_keys(self) -> None:
        # we add the total number of the requested keys
        self._buffer.append(len(self._result.keys))
        # then we add the keys
        for key in self._result.keys:
            self._buffer.append(DataKeyType.STRING)
            self._buffer.extend(get_bytes(key))
            self._buffer.append(STRING_SPLITER)

    def build_unique_value(self):
        self._buffer.append(0)


class AdHocRequestBase(shared.AdHocRequestBase, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes) -> "AdHocRequestBase":
        data = RequestBase.gs_parse(raw_request)
        game_server_public_ip = inet_ntoa(raw_request[3:7])
        game_server_public_port = int.from_bytes(raw_request[7:9], byteorder="big")
        data = AdHocRequestBase(
            **data.model_dump(),
            game_server_public_ip=game_server_public_ip,
            game_server_public_port=game_server_public_port,
        )
        return data


class AdHocResponseBase(ResponseBase):
    _result: AdHocResultBase
    _buffer: bytearray

    def __init__(self, result: ResultBase) -> None:
        super().__init__(result)
        self._buffer = bytearray()
