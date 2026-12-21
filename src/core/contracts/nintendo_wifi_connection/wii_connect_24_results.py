from .http import NintendoHttpResultBase


class WiiConnect24Result(NintendoHttpResultBase):
    """Backend result for wii connect 24."""

    mail_fields: dict[str, str | int] = {}
    mail_outcome: str = ""
    accepted: dict[int, bool] = {}
    interval: str = ""
    mail_check: tuple[str, int, int, str] | None = None
    delivery: tuple[list[bytes], int, int] | None = None

    grant_envelope: str = ""

    asset_modified: float | None = None
    asset_size: int = 0
    asset_type: str = ""
    asset_tag: str = ""
