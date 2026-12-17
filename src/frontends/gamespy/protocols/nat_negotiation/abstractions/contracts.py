import core.contracts.nat_negotiation.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.nat_negotiation.base import MAGIC_DATA as MAGIC_DATA
from core.contracts.nat_negotiation.base import CommonResultBase as CommonResultBase
from core.contracts.nat_negotiation.base import ResultBase as ResultBase
from frontends.gamespy.library.extentions.bytes_extentions import ip_to_4_bytes


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        data.command_name = raw_request[7]
        data_dict = data.model_dump()
        data_dict["version"] = int(raw_request[6])
        data_dict["cookie"] = int.from_bytes(raw_request[8:12])
        data = RequestBase(**data_dict)
        return data


class ResponseBase(lib.ResponseBase):
    _result: ResultBase
    sending_buffer: bytes

    def __init__(self, result: ResultBase) -> None:
        assert issubclass(type(result), ResultBase)
        super().__init__(result)

    def build(self) -> None:
        data = bytearray()
        data.extend(MAGIC_DATA)
        data.append(self._result.version)
        data.append(self._result.packet_type.value)
        data.extend(self._result.cookie.to_bytes(4))
        self.sending_buffer = bytes(data)


class CommonRequestBase(shared.CommonRequestBase, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes) -> "CommonRequestBase":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["port_type"] = int(raw_request[12])
        data_dict["client_index"] = int(raw_request[13])
        data_dict["use_game_port"] = bool(raw_request[14])
        data = CommonRequestBase(**data_dict)
        return data


class CommonResponseBase(ResponseBase):
    _result: CommonResultBase

    def build(self) -> None:
        super().build()
        data = bytearray()
        data.extend(self.sending_buffer)
        data.append(self._result.port_type.value)
        data.append(self._result.client_index.value)
        data.append(int(self._result.use_game_port))
        data.extend(ip_to_4_bytes(self._result.public_ip_addr))
        data.extend(self._result.public_port.to_bytes(2))
        self.sending_buffer = bytes(data)
