from core.contracts.gateway import GatewayResultBase


class TonyHawkResult(GatewayResultBase):
    """Backend result for tony hawk."""

    lines: list[str] | None = None
    motd: bool = False
    vault_file: bool = False
    uploaded: bool = False
