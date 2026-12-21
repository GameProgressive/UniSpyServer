from frontends.gamespy.library.extentions.bytes_extentions import ip_to_4_bytes
from frontends.gamespy.library.extentions.encoding import get_bytes
from frontends.gamespy.protocols.query_report.aggregates.peer_room_info import (
    PeerRoomInfo,
)

from ...rooms import gamespy_fields
from ..abstractions.contracts import (
    AdHocResponseBase,
    ResponseBase,
    ServerListUpdateOptionResponseBase,
)
from ..aggregates.enums import (
    DataKeyType,
    GameServerFlags,
    ResponseType,
)
from ..aggregates.exceptions import (
    SBException,
)
from ..aggregates.server_info_builder import (
    build_server_info_header,
)
from ..aggregates.string_flags import (
    ALL_SERVER_END_FLAG,
    NTS_STRING_FLAG,
    STRING_SPLITER,
)
from .results import (
    PUSH_KEYS,
    P2PGroupRoomListResult,
    PushKeysResult,
    ServerFullInfoListResult,
    ServerInfoResult,
    ServerMainListResult,
)


def _frame(payload: bytes | bytearray) -> bytes:
    size = len(payload) + 2
    if size > 65535:
        raise SBException("Push frame too large")
    return size.to_bytes(2, "big") + bytes(payload)


class PushKeysResponse(ResponseBase):
    _result: PushKeysResult

    def __init__(self, result: PushKeysResult) -> None:
        super().__init__(result)

    def build(self) -> None:
        payload = bytearray([ResponseType.PUSH_KEYS_MESSAGE, len(self._result.keys)])
        for key, kind in self._result.keys:
            payload.append(kind)
            payload.extend(key.encode("ascii") + b"\0")
        self.sending_buffer = _frame(payload)


class PushServerResponse(AdHocResponseBase):
    _result: ServerInfoResult

    def __init__(self, result: ServerInfoResult) -> None:
        super().__init__(result)

    def build(self) -> None:
        info = self._result.game_server_info
        payload = bytearray([ResponseType.PUSH_SERVER_MESSAGE])
        payload.extend(build_server_info_header(GameServerFlags.HAS_KEYS_FLAG, info))
        for key, kind in PUSH_KEYS:
            value = info.data.get(key, "")
            if kind == DataKeyType.STRING:
                payload.extend(get_bytes(value.replace("\0", "")))
                payload.append(0)
            else:
                payload.append(
                    int(value)
                    if value.isascii()
                    and value.isdecimal()
                    and len(value) <= 3
                    and int(value) <= 255
                    else 0
                )
        self.sending_buffer = _frame(payload)


class DeleteServerInfoResponse(AdHocResponseBase):
    _result: ServerInfoResult

    def __init__(self, result: ServerInfoResult) -> None:
        assert isinstance(result, ServerInfoResult)
        super().__init__(result)

    def build(self) -> None:
        buffer = bytearray()
        buffer.append(ResponseType.DELETE_SERVER_MESSAGE)
        buffer.extend(ip_to_4_bytes(self._result.game_server_info.host_ip_address))
        self.sending_buffer = bytes(buffer)


class PushDeleteResponse(DeleteServerInfoResponse):
    _result: ServerInfoResult

    def __init__(self, result: ServerInfoResult) -> None:
        super().__init__(result)

    def build(self) -> None:
        super().build()
        self.sending_buffer = _frame(
            self.sending_buffer
            + self._result.game_server_info.query_report_port.to_bytes(2)
        )


class ServerInfoResponse(AdHocResponseBase):
    _result: ServerInfoResult

    def __init__(self, result: ServerInfoResult) -> None:
        assert isinstance(result, ServerInfoResult)
        super().__init__(result)
        self._buffer = bytearray()

    def build(self) -> None:
        self._buffer.append(ResponseType.PUSH_SERVER_MESSAGE)
        self.__build_single_server_full_info()
        self.sending_buffer = len(self._buffer).to_bytes(2, "big") + bytes(self._buffer)

    def __build_single_server_full_info(self):
        header = build_server_info_header(
            GameServerFlags.HAS_FULL_RULES_FLAG, self._result.game_server_info
        )
        self._buffer.extend(header)
        if self._result.game_server_info.data is not None:
            data_str = ServerInfoResponse._build_kv(self._result.game_server_info.data)
            self._buffer.extend(data_str)

    @staticmethod
    def _build_kv(data: dict) -> bytearray:
        buffer = bytearray()
        for k, v in data.items():
            buffer.extend(get_bytes(k))
            buffer.append(STRING_SPLITER)
            buffer.extend(get_bytes(v))
            buffer.append(STRING_SPLITER)
        return buffer


class P2PGroupRoomListResponse(ServerListUpdateOptionResponseBase):
    _result: P2PGroupRoomListResult

    def __init__(self, result: P2PGroupRoomListResult) -> None:
        assert isinstance(result, P2PGroupRoomListResult)
        super().__init__(result)

    def build(self) -> None:
        super().build()
        self.build_server_keys()
        self.build_unique_value()
        self._build_servers_full_info()
        self.sending_buffer = bytes(self._buffer)

    def _build_servers_full_info(self):
        # we have to add a server with group ip 0 to make peer sdk finish the sb process
        empty_info = PeerRoomInfo(game_name="", groupid=0, hostname="")
        self._result.peer_room_info.append(empty_info)
        for room in self._result.peer_room_info:
            self._buffer.append(GameServerFlags.HAS_KEYS_FLAG)
            group_id_bytes = room.group_id.to_bytes(length=4)
            self._buffer.extend(group_id_bytes)
            # get gamespy format dict
            gamespy_dict = gamespy_fields(room)
            for key in self._result.keys:
                self._buffer.append(NTS_STRING_FLAG)
                value = gamespy_dict[key] if key in gamespy_dict.keys() else ""
                self._buffer.extend(get_bytes(value))
                self._buffer.append(STRING_SPLITER)
        # apped end flag
        end_flag = b"\x00\x00\x00\x00"
        self._buffer.extend(end_flag)


class ServerMainListResponse(ServerListUpdateOptionResponseBase):
    _result: ServerMainListResult

    def __init__(self, result: ServerMainListResult) -> None:
        assert isinstance(result, ServerMainListResult)
        super().__init__(result)

    def __add_key_value_to_buffer(self, value):
        self._buffer.append(NTS_STRING_FLAG)
        self._buffer.extend(get_bytes(value))
        self._buffer.append(STRING_SPLITER)

    def __check_key_existance(self):
        for info in self._result.servers_info:
            for key in self._result.keys:
                if key not in info.data:
                    raise SBException(
                        f"key:{key} is not in server info, please check database"
                    )

    def __build_servers_full_info(self):
        for info in self._result.servers_info:
            last_header = build_server_info_header(self._result.flag, info)
            self._buffer.extend(last_header)
            for key in self._result.keys:
                value = info.data[key]
                self.__add_key_value_to_buffer(value)

    def __build_tail(self):
        # after all server is added we add the tail
        self._buffer.extend(ALL_SERVER_END_FLAG)

    def build(self) -> None:
        super().build()
        self.build_server_keys()
        self.build_unique_value()
        self.__check_key_existance()
        self.__build_servers_full_info()
        self.__build_tail()
        self.sending_buffer = bytes(self._buffer)


class ServerFullInfoListResponse(ServerListUpdateOptionResponseBase):
    """
    currently we send all server info to game to make it pass HAS_FULL_RULES_FLAG
    todo check how this cmd is handled
    """

    _result: ServerFullInfoListResult

    def __init__(self, result: ServerFullInfoListResult) -> None:
        assert isinstance(result, ServerFullInfoListResult)
        super().__init__(result)

    def build(self) -> None:
        """
        adhoc data can contains multiple message,
        gamespy will read the response to the end
        """
        # cryptheader is nessesary for make the connection with server browser
        super().build()
        push_buffer = bytearray()
        for info in self._result.servers_info:
            result = ServerInfoResult(game_server_info=info)
            response = ServerInfoResponse(result)
            response.build()
            push_buffer.extend(response.sending_buffer)
        # we append the push server full info response (Adhoc response) to the crypt header
        self._buffer = self._buffer + push_buffer
        self.sending_buffer = bytes(self._buffer)
