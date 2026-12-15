from core.contracts.presence_connection_manager.enums import GPStatusCode
from backends.library.abstractions.contracts import DataResponse, RequestBase
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import Profiles, SubProfiles, Friendlist, Users
from core.contracts.presence_search_player.base import RequestBase as Query
from core.contracts.presence_search_player.directory import DirectoryResult, Match
from ..presence_connection_manager.tickets import resolve


class DirectoryRequest(RequestBase):
    data: Query


class DirectoryResponse(DataResponse):
    result: DirectoryResult


class PMatchHandler(HandlerBase):
    _request: DirectoryRequest
    response: DirectoryResponse

    def _data_operate(self) -> None:
        req = self._request.data
        fields = req.request_dict
        actor = int(fields["profileid"])
        db = self._session
        if db.get(Profiles, actor) is None:
            raise ValueError("Unknown profile")
        query = (
            db.query(Profiles)
            .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
            .join(Users, Users.id == Profiles.user_id)
            .filter(
                SubProfiles.namespace_id == req.namespace_id,
                Profiles.id != actor,
                Profiles.status != GPStatusCode.OFFLINE,
                Users.banned.is_(False),
                Users.deleted.is_(False),
            )
        )
        if fields.get("productid"):
            query = query.filter(SubProfiles.product_id == int(fields["productid"]))
        elif (game := fields.get("gamename")) and game.lower() != "none":
            query = query.filter(SubProfiles.game_name == game)
        rows = query.order_by(Profiles.id).limit(512).all()
        self._result = DirectoryResult(
            matches=[
                Match(
                    profile_id=p.id,
                    nick=p.nick,
                    status=p.status_string or "",
                    code=int(p.status),
                )
                for p in rows
            ]
        )


class ProfileListHandler(HandlerBase):
    _request: DirectoryRequest
    response: DirectoryResponse

    def _data_operate(self) -> None:
        req = self._request.data
        f = req.request_dict
        target = int(f["searchprofileid"])
        limit = int(f.get("maxresults", "0"))
        if limit < 0:
            raise ValueError("Negative maxresults")
        db = self._session
        profile = (
            db.query(Profiles)
            .join(SubProfiles)
            .filter(Profiles.id == target, SubProfiles.namespace_id == req.namespace_id)
            .first()
        )
        if profile is None:
            self._result = DirectoryResult()
            return
        if not int((profile.extra_info or {}).get("publicmask", 0)) & 64:
            owner = resolve(f.get("lt") or f.get("loginticket", ""))
            player = db.get(Profiles, owner) if owner else None
            if not player or player.user_id != profile.user_id:
                self._result = DirectoryResult(hidden=True)
                return
        rows = (
            db.query(Friendlist)
            .filter_by(profile_id=target, namespace_id=req.namespace_id)
            .order_by(Friendlist.target_id)
            .limit(min(limit or 4096, 4096))
        )
        self._result = DirectoryResult(buddies=[r.target_id for r in rows])
