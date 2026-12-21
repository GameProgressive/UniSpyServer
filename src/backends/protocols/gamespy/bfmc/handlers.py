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
    "statistics.player_info": statistics.player_info,
    "clans.leaderboard": clans.leaderboard,
    "clans.info": clans.info,
    "clans.members": clans.members,
}
_WRITE = {
    "createclan",
    "updateclan",
    "disband",
    "changerank",
    "addmember",
    "deletemember",
    "clanmessage",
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
        try:
            params = request.params
            if params is None:
                raise ValueError
            if request.action == "statistics.leaderboard":
                body = statistics.leaderboard(db, request.ranking)
            elif request.action in _READ:
                body = _READ[request.action](db, params)
            elif request.action in _WRITE:
                body = clans.mutate(db, request.action, params)
            else:
                return BFMCResult(status=404)
        except ValueError:
            return BFMCResult(status=400, data={"outcome": "failed"})
        except SQLAlchemyError:
            return BFMCResult(status=503, data={"outcome": "failed"})
        return BFMCResult(
            data=body if isinstance(body, dict) else {"outcome": body},
        )
