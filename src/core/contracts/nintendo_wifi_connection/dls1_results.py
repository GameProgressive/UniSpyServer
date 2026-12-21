from pydantic import BaseModel

from .http import NintendoHttpResultBase


class DownloadEntry(BaseModel):
    filename: str
    description: str
    attributes: tuple[str, str, str]
    size: int


class DLS1Result(NintendoHttpResultBase):
    """Backend result for dls1."""

    public_url: str = ""
    rows: list[DownloadEntry] | None = None
    count: int | None = None
    grant_envelope: str = ""
