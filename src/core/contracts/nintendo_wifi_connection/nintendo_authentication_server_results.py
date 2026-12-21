from .http import NintendoHttpResultBase


class NASResult(NintendoHttpResultBase):
    """Backend result for nintendo authentication server."""

    grant_envelope: str = ""
    fields: dict[str, str] | None = None
