from core.contracts.gcdkey.results import PacketResult, Reply
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.protocols.gcdkey.contracts.requests import xcode


def encode(reply: Reply) -> bytes:
    signed = int.from_bytes(reply.session_key.to_bytes(4), signed=True)
    body = f"\\cd\\{reply.key_hash}\\skey\\{signed}\\"
    if reply.error is not None:
        frame = f"\\unok\\{body}errmsg\\{reply.error}\\"
    elif reply.challenge is not None:
        frame = f"\\ison\\{body}pch\\{reply.challenge}\\"
    else:
        frame = f"\\uok\\{body}"
    return xcode(frame.encode("ascii"))


class PacketResponse(ResponseBase):
    def build(self) -> None:
        assert isinstance(self._result, PacketResult)
        assert self._result.reply is not None
        self.sending_buffer = encode(self._result.reply)
