from core.contracts.gateway import GatewayResultBase


class NWMasterResult(GatewayResultBase):
    """Backend result for neverwinter nights master."""

    outcome: str | None = None
    version: str = ""
    motd: str = ""
    keys: list[tuple[str, bool, int]] = []
    buddies: list[tuple[str, str, int]] = []
    flag: int = 0
