from .http import NintendoHttpResultBase


class WAPPResult(NintendoHttpResultBase):
    """Backend result for wapp."""

    asset_modified: float | None = None
    asset_size: int = 0
    asset_type: str = ""
    asset_tag: str = ""
