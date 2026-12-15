"""EA Crysis 2 PC telemetry and downloadable webdata."""

from urllib.parse import unquote

from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

from . import telemetry, webdata

_WEB = "/webdata/pc/"


def handle(db: Session, request: Request) -> Response:
    if request.path in telemetry.UPLOAD_PATHS:
        if request.method != "POST":
            return Response(status=405)
        return telemetry.store(db, request)
    if request.path.startswith(_WEB):
        if request.method not in ("GET", "HEAD"):
            return Response(status=405)
        return webdata.download(db, unquote(request.path[len(_WEB) :]))
    return Response(status=404)
