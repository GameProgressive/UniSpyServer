from core.contracts.gateway import GatewayResultBase


class CNCOnlineResult(GatewayResultBase):
    modified: str = ""
    """Backend result for command and conquer."""
