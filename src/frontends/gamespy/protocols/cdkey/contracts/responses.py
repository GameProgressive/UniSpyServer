import re
from ..abstractions.contracts import ResponseBase
from ..contracts.results import PacketResult, Reply
from .requests import xcode

ERRORS = {
    "invalid_key": "Invalid CD Key",
    "invalid_response": "Bad Response",
    "unavailable": "Invalid authentication",
    "occupied": "CD Key in use",
}


def encode(reply: Reply) -> bytes:
    if reply.key_hash and not re.fullmatch("[a-f0-9]{32}", reply.key_hash):
        raise ValueError("Invalid key identifier")
    if reply.challenge is not None and not re.fullmatch(
        "[a-f0-9]{32}", reply.challenge
    ):
        raise ValueError("Invalid challenge")
    signed = int.from_bytes(reply.session_key.to_bytes(4), signed=True)
    body = f"\\cd\\{reply.key_hash}\\skey\\{signed}\\"
    if reply.error is not None:
        frame = f"\\unok\\{body}errmsg\\{ERRORS[reply.error]}\\"
    elif reply.challenge is not None:
        frame = f"\\ison\\{body}pch\\{reply.challenge}\\"
    else:
        frame = f"\\uok\\{body}"
    return xcode(frame.encode("ascii"))


class PacketResponse(ResponseBase):
    _result: PacketResult

    def __init__(self, result: PacketResult) -> None:
        assert isinstance(result, PacketResult)
        super().__init__(result)

    def build(self) -> None:
        assert isinstance(self._result, PacketResult)
        assert self._result.reply is not None
        self.sending_buffer = encode(self._result.reply)
