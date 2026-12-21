"""Battlefield 2 Modern Combat HTTP endpoints."""

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.gamespy.bfmc_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gamespy.bfmc_results import BFMCResult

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
    _result: BFMCResult
    response: BFMCResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.BFMCRequest) -> BFMCResult:
        if request.method not in ("GET", "POST", "HEAD"):
            return BFMCResult(status=405)
        try:
            params = dict(request.parameters())
            if request.path in _READ:
                body = _READ[request.path](db, params)
            elif request.path in _WRITE:
                if request.method == "HEAD":
                    return BFMCResult(status=405)
                body = clans.mutate(db, _WRITE[request.path], params)
            else:
                return BFMCResult(status=404)
        except ValueError:
            return BFMCResult(status=400, data={"outcome": "ERROR"})
        except SQLAlchemyError:
            return BFMCResult(status=503, data={"outcome": "ERROR"})
        return BFMCResult(
            data=body if isinstance(body, dict) else {"outcome": body},
            headers={"content-type": "text/plain", "cache-control": "no-store"},
        )
