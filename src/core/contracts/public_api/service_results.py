from core.contracts.gateway import GatewayResultBase


class CatalogResult(GatewayResultBase):
    """Backend result for service."""

    event_state: str | None = None
