import socket

from ..abstractions.contracts import (
    CommonResponseBase,
    ResponseBase,
)
from .results import (
    AddressCheckResult,
    ConnectResult,
    ErtAckResult,
    InitResult,
    NatifyResult,
)


class InitResponse(CommonResponseBase):
    _result: InitResult

    def __init__(self, result: InitResult) -> None:
        assert isinstance(result, InitResult)
        super().__init__(result)


class ErcAckResponse(InitResponse):
    _result: ErtAckResult

    def __init__(self, result: ErtAckResult) -> None:
        assert isinstance(result, ErtAckResult)
        super().__init__(result)


class NatifyResponse(CommonResponseBase):
    _result: NatifyResult

    def __init__(self, result: NatifyResult) -> None:
        assert isinstance(result, NatifyResult)
        super().__init__(result)


class AddressCheckResponse(CommonResponseBase):
    _result: AddressCheckResult

    def __init__(self, result: AddressCheckResult) -> None:
        assert isinstance(result, AddressCheckResult)
        super().__init__(result)


class ConnectResponse(ResponseBase):
    _result: ConnectResult

    def __init__(self, result: ConnectResult) -> None:
        assert isinstance(result, ConnectResult)
        super().__init__(result)

    def build(self) -> None:
        assert self._result.ip is not None
        assert self._result.port is not None
        assert self._result.status is not None
        super().build()
        data = bytearray()
        data.extend(self.sending_buffer)
        data.extend(socket.inet_aton(self._result.ip))
        data.extend(self._result.port.to_bytes(2))
        # got your data
        data.append(1)
        data.append(self._result.status.value)
        self.sending_buffer = bytes(data)
