from backends.library.abstractions.contracts import OKResponse


class QueryReportAck(OKResponse):
    """QR acknowledgements have no payload beyond the success message."""

    message: str = "ok"
