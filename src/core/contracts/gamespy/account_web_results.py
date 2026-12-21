from core.contracts.gateway import GatewayResultBase


class AccountWebResult(GatewayResultBase):
    use_default: bool = False
    """Backend result for account web."""
