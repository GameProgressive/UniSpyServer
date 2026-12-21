from .http import NintendoHttpResultBase


class WiiConnect24Result(NintendoHttpResultBase):
    """Backend result for wii connect 24."""

    mail_fields: dict[str, str] | None = None
    mail_check: tuple[str, int, int, str] | None = None
    delivery: tuple[list[bytes], int, int] | None = None

    grant_envelope: str = ""
