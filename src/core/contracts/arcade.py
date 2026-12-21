from .gateway import Message


class ArcadeFields(Message):
    pairs: list[tuple[str, str]]
    params: dict[str, str]
    search: dict[str, str] = {}
    error: str = ""
    upload: bytes | None = None
    size: int = 0
    service_path: str = ""
    services: list[str] = []
    features: list[str] = []
