from core.contracts.gateway import GatewayResultBase


class TonyHawkResult(GatewayResultBase):
    """Backend result for tony hawk."""

    lines: list[str] | None = None
    uploaded: bool = False
