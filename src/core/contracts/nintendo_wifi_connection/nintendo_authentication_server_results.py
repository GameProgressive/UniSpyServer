from .http import NintendoHttpResultBase


class NASResult(NintendoHttpResultBase):
    """Backend result for nintendo authentication server."""

    grant_envelope: str = ""
    outcome: str = ""
    reason: str = ""
    token: str = ""
    user_id: int = 0
    host: str = ""
    service_token: bool = False
    matches: dict[str, list[bool]] = {}
    node: str = ""
