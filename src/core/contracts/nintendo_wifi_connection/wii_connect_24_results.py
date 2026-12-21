from .http import NintendoHttpResultBase


class WiiConnect24Result(NintendoHttpResultBase):
    """Backend result for wii connect 24."""

    mail_check: tuple[str, int, int, str] | None = None
