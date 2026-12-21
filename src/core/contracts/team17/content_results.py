from core.contracts.gateway import GatewayResultBase


class Team17Result(GatewayResultBase):
    length: int = 0
    media_type: str = ""
    cache_policy: str = ""
    """Backend result for content."""
