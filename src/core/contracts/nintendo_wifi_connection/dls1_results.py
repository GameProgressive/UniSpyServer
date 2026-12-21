from .http import NintendoHttpResultBase


class DLS1Result(NintendoHttpResultBase):
    """Backend result for dls1."""

    rows: list[list[str]] | None = None
    count: int | None = None
    grant_envelope: str = ""
