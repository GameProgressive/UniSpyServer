from core.contracts.gateway import GatewayResultBase


class ArcadeResult(GatewayResultBase):
    """Backend result for arcade."""

    catalog: dict | None = None
