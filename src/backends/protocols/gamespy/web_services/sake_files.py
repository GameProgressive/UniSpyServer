"""SAKE file storage. The SDK shares files by game and generated id."""

from core.settings import runtime_options

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Games, Profiles, Users
from backends.library.database.sake_files import SakeFile
from core.contracts.web_services.sake_files import (
    MAX_UPLOAD_BYTES,
    FileRequest,
    FileResponse,
    FileResult,
)

from .data import profile_for

OWNER_QUOTA_BYTES = int(
    runtime_options.get("UNISPY_SAKE_FILE_OWNER_QUOTA_BYTES", str(256 * 1024**2))
)
if OWNER_QUOTA_BYTES <= 0:
    raise ValueError("UNISPY_SAKE_FILE_OWNER_QUOTA_BYTES must be positive")

# Original ghttp sends only gameid and pid. Deployments whose clients can
# provide WebServices tokens can require proof of the requesting identity.
REQUIRE_SESSION = runtime_options.get("UNISPY_SAKE_FILE_REQUIRE_SESSION", "0") == "1"


def transfer(
    db: Session, request: FileRequest, payload: bytes
) -> tuple[FileResponse, bytes]:
    invalid = FileResponse(result=FileResult.MISSING_PARAMETER), b""
    missing = FileResponse(result=FileResult.FILE_NOT_FOUND), b""
    download = request.file_id is not None
    if download and payload:
        return invalid
    if len(payload) > MAX_UPLOAD_BYTES:
        return FileResponse(result=FileResult.FILE_TOO_LARGE), b""

    game = db.get(Games, request.game_id)
    if game is None or game.disabled:
        return missing if download else invalid

    if request.session_token is not None:
        if (
            profile_for(db, request.game_id, request.session_token)
            != request.profile_id
        ):
            return invalid
    elif REQUIRE_SESSION:
        return invalid

    profile = (
        select(Profiles.id)
        .join(Users)
        .where(
            Profiles.id == request.profile_id,
            Users.banned.is_(False),
            Users.deleted.is_(False),
        )
    )
    # Serialize all uploads for an owner before checking the quota. Separate
    # statements see the preceding uploader's commit under READ COMMITTED.
    if not download:
        profile = profile.with_for_update(of=Profiles)
    if db.scalar(profile) is None:
        return invalid

    if download:
        entry = db.scalar(
            select(SakeFile).where(
                SakeFile.id == request.file_id, SakeFile.game_id == request.game_id
            )
        )
        if entry is None:
            return missing
        return FileResponse(
            result=FileResult.SUCCESS,
            file_name=entry.file_name,
            media_type=entry.media_type,
        ), entry.payload

    usage = db.scalar(
        select(func.sum(func.octet_length(SakeFile.payload))).where(
            SakeFile.game_id == request.game_id, SakeFile.owner_id == request.profile_id
        )
    )
    if (usage or 0) + len(payload) > OWNER_QUOTA_BYTES:
        return FileResponse(result=FileResult.FILE_TOO_LARGE), b""

    # Never use a caller-provided id or filename as the destination.
    entry = SakeFile(
        game_id=request.game_id,
        owner_id=request.profile_id,
        file_name=request.file_name,
        media_type=request.media_type,
        payload=payload,
    )
    db.add(entry)
    db.flush()
    return FileResponse(result=FileResult.SUCCESS, file_id=entry.id), b""
