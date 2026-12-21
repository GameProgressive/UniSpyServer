"""Tony Hawk Underground catalog and upload metadata."""

from dataclasses import dataclass
from typing import Literal

from .gateway import Message as Contract

HOST = "www.thugonline.com"
HOST2 = "www.thug2online.com"
UPLOAD = "/cgi-bin/upload2.pl"
MAX_FILE = 80 * 1024
MAX_REQUEST = MAX_FILE + 16 * 1024
MAX_LIST = 99999


@dataclass(frozen=True)
class Upload:
    filetype: str
    filename: str
    player: str
    description: str
    uniqueid: str
    checksum: int
    metadata: dict[str, str]


class Command(Contract):
    operation: Literal["upload", "download"] = "download"
    vault: Literal["none", "public", "pending", "file"] = "none"
    root: str = ""
    file_name: str = ""
    review: bool = False
    asset_host: str = ""
    asset_path: str = ""
    storage_name: str = ""
    public_line: str = ""
    review_line: str = ""
    upload: Upload | None = None
