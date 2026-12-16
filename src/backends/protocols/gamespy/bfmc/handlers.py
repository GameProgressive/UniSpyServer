"""Battlefield 2 Modern Combat HTTP endpoints."""

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.gamespy.bfmc_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Response

from . import clans, statistics
from .requests import BFMCRequest
from .responses import BFMCResponse

_READ = {
    "/BFMC/Stats/getplayerinfo.aspx": statistics.player_info,
    "/BFMC/Stats/stats.aspx": statistics.leaderboard,
    "/BFMC/Clans/leaderboard.aspx": clans.leaderboard,
    "/BFMC/Clans/claninfo.aspx": clans.info,
    "/BFMC/Clans/clanmembers.aspx": clans.members,
}
_WRITE = {
    f"/BFMC/Clans/{cmd}.aspx": cmd
    for cmd in (
        "createclan",
        "updateclan",
        "disband",
        "changerank",
        "addmember",
        "deletemember",
        "clanmessage",
    )
}


class BFMCHandler(HandlerBase[BFMCRequest]):
    _request: BFMCRequest
    _result: Response
    response: BFMCResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.BFMCRequest) -> Response:
        if request.method not in ("GET", "POST", "HEAD"):
            return Response(status=405)
        try:
            params = dict(request.command.parameters())
            if request.path in _READ:
                body = _READ[request.path](db, params)
            elif request.path in _WRITE:
                if request.method == "HEAD":
                    return Response(status=405)
                body = clans.mutate(db, _WRITE[request.path], params)
            else:
                return Response(status=404)
        except ValueError:
            return Response(status=400, body=b"ERROR")
        except SQLAlchemyError:
            return Response(status=503, body=b"ERROR")
        return Response(
            body=body.encode(),
            headers={"content-type": "text/plain", "cache-control": "no-store"},
        )
