from core.contracts.gateway import GatewayResultBase


class Crysis2Result(GatewayResultBase):
    """Backend result for crysis 2."""

    resource: str = ""
    selected: str = ""
    cvars: str = ""
