from core.contracts.gateway import GatewayResultBase

from .patch_tracking_results import Download


class ArcadeResult(GatewayResultBase):
    """Backend result for arcade."""

    media_type: str = ""
    cache: str = ""
    location: str = ""
    services: list[dict] = []
    room_token: bytes | None = None
    download: Download | None = None
    catalog: dict | None = None
