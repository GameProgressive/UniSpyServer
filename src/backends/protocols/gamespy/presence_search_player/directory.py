from sqlalchemy import and_, func, or_

from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import Friendlist, Profiles, SubProfiles, Users
from backends.protocols.gamespy.presence_connection_manager.tickets import resolve
from core.contracts.presence_connection_manager.enums import GPStatusCode
from core.contracts.presence_search_player.directory import DirectoryResult, Match
from core.contracts.presence_search_player.exceptions import GPParseException

from .requests import DirectoryRequest as DirectoryRequest
from .requests import PMatchRequest, ProfileListRequest
from .responses import DirectoryResponse as DirectoryResponse
from .responses import PMatchResponse, ProfileListResponse


class PMatchHandler(HandlerBase):
    _request: PMatchRequest
    _result: DirectoryResult
    response: PMatchResponse

    @staticmethod
    def _parse_id(value: str) -> int:
        value = value.strip()
        if not value.isascii() or not value.isdigit() or len(value) > 10:
            raise GPParseException()
        number = int(value)
        if number > 0xFFFFFFFF:
            raise GPParseException()
        return number

    def _data_operate(self) -> None:
        req = self._request.data
        fields = req.request_dict
        actor = self._parse_id(fields.get("profileid", ""))
        product = self._parse_id(fields["productid"]) if "productid" in fields else None
        db = self._session
        if db.get(Profiles, actor) is None:
            raise GPParseException()
        query = (
            db.query(
                Profiles.id, Profiles.nick, Profiles.status_string, Profiles.status
            )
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
        # The SDK appends the caller's game even when requesting another product.
        if product is not None:
            # An explicit INVITETO list overrides the current product, even if empty.
            query = query.filter(
                or_(
                    Profiles.extra_info.contains({"invitable_products": [product]}),
                    and_(
                        Profiles.extra_info["invitable_products"].is_(None),
                        SubProfiles.product_id == product,
                    ),
                )
            )
        elif (game := fields.get("gamename", "").strip().lower()) and game != "none":
            query = query.filter(func.lower(SubProfiles.game_name) == game)
        rows = query.distinct().order_by(Profiles.id).limit(512).all()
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
    _request: ProfileListRequest
    _result: DirectoryResult
    response: ProfileListResponse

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
            owner = resolve(f.get("lt") or f.get("loginticket", ""), db)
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
