"""Metadata for binary transfers between WebServices and the backend.

The HTTP body carries the original file bytes. Only the small metadata model
travels in a JSON header, so arbitrary binary data needs no text conversion.
"""

from enum import IntEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

import core.contracts.base as core
from core.settings import runtime_options

FILE_PATH = "/GameSpy/WebServices/SakeFileHandler"
METADATA = "X-UniSpy-File"
MAX_UPLOAD_BYTES = int(
    runtime_options.get("UNISPY_SAKE_FILE_MAX_UPLOAD_BYTES", str(32 * 1024**2))
)
if MAX_UPLOAD_BYTES <= 0:
    raise ValueError("UNISPY_SAKE_FILE_MAX_UPLOAD_BYTES must be positive")

Identifier = Annotated[int, Field(gt=0, le=2147483647)]


class FileResult(IntEnum):
    SUCCESS = 0
    BAD_METHOD = 1
    BAD_FILE_COUNT = 2
    MISSING_PARAMETER = 3
    FILE_NOT_FOUND = 4
    FILE_TOO_LARGE = 5
    SERVER_ERROR = 6


class FileMetadata(BaseModel):
    file_name: str | None = Field(default=None, max_length=255, pattern=r"^[ -~]+$")
    media_type: str = Field(
        default="application/octet-stream",
        max_length=127,
        pattern=r"^[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+$",
    )


class FileRequest(FileMetadata):
    game_id: Identifier
    profile_id: Identifier
    # A missing file id requests a new, immutable upload.
    file_id: Identifier | None = None
    session_token: str | None = Field(
        default=None, min_length=1, max_length=512, pattern=r"^[!-~]+$", repr=False
    )


class FileResponse(FileMetadata):
    result: FileResult
    file_id: Identifier | None = None


class TransferRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid", ser_json_bytes="base64", val_json_bytes="base64"
    )
    metadata: FileRequest
    payload: bytes = Field(max_length=MAX_UPLOAD_BYTES)


class TransferResult(core.ResultBase):
    metadata: FileResponse
    payload: bytes
