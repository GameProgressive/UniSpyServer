from .http import NintendoHttpResultBase


class DLS1Result(NintendoHttpResultBase):
    """Backend result for dls1."""

    grant_envelope: str = ""
