from pydantic import Field

from .gateway import Message


class ArcadeFields(Message):
    action: str
    host: str = ""
    asset_path: str = ""
    asset_query: str = ""
    aliases: bool = False
    include_files: bool = False
    service: str = ""
    version: int = -1
    profile: int | None = None
    owner: int | None = None
    grant: str = Field(default="", repr=False)
    params: dict[str, str] = {}
    ids: list[int] = Field(default_factory=list, max_length=2)
    file_id: int = 0
    game: str = ""
    servers: bool = False
    media_type: str = ""
    room_token: bytes | None = Field(default=None, repr=False)
