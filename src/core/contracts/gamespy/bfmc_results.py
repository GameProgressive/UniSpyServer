from core.contracts.gateway import GatewayResultBase


class BFMCResult(GatewayResultBase):
    """Backend result for bfmc."""

    data: dict | None = None
