from .http import NintendoHttpResultBase


class NASResult(NintendoHttpResultBase):
    """Backend result for nintendo authentication server."""

    password_salt: str = ""
