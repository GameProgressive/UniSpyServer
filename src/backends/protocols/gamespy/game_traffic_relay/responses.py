from backends.library.abstractions.contracts import OKResponse


class GtrHeartBeatResponse(OKResponse):
    """Heartbeat ACK carries only the standard success message."""

    message: str = "ok"
