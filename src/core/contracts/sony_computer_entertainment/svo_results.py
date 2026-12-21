from core.contracts.gateway import GatewayResultBase


class SVOResult(GatewayResultBase):
    """Backend result for svo."""

    account_id: int = 0
    created: str = ""
    domain: str = ""
    ip: str = ""
    motd: str = ""
