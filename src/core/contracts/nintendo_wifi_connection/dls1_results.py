from .http import NintendoHttpResultBase


class DLS1Result(NintendoHttpResultBase):
    """Backend result for dls1."""

    public_url: str = ""
    rows: list[list[str]] | None = None
    count: int | None = None
    grant_envelope: str = ""
