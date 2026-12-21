from backends.services.account_grants import owns
from datetime import datetime

from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import Profiles, SubProfiles, Users
from backends.protocols.gamespy.partner import is_managed
from backends.services import game_auth
from core.contracts.presence_search_player.enums import (
    SearchType,
)
from core.contracts.presence_search_player.exceptions import (
    CheckException,
    GPException,
    GPNewUserBadPasswordException,
)
from core.contracts.presence_search_player.results import (
    CheckResult,
    NewUserResult,
    NickResultData,
    NicksResult,
    OthersListData,
    OthersListResult,
    OthersResult,
    OthersResultData,
    SearchResult,
    SearchResultData,
    SearchUniqueResult,
    UniqueSearchResult,
    ValidResult,
)

from . import data
from .requests import (
    CheckRequest,
    NewUserRequest,
    NicksRequest,
    OthersListRequest,
    OthersRequest,
    SearchRequest,
    SearchUniqueRequest,
    UniqueSearchRequest,
    ValidRequest,
)
from .responses import (
    CheckResponse,
    NewUserResponse,
    NicksResponse,
    OthersListResponse,
    OthersResponse,
    SearchResponse,
    SearchUniqueResponse,
    UniqueSearchResponse,
    ValidResponse,
)


class CheckHandler(HandlerBase):
    """
    todo: whether need check the partner id, which means whether we need to check subprofiles
    """

    _request: CheckRequest
    _result: CheckResult
    response: CheckResponse

    def _data_operate(self) -> None:
        from backends.services.client_sessions import attach

        req = self._request.data
        if req.login_ticket and game_auth.remote():
            from backends.protocols.gamespy.presence_connection_manager.tickets import (
                resolve,
            )

            pid = resolve(req.login_ticket, self._session)
            if pid is None or not data.matches_ticket_profile(
                pid, req.email, req.nick, req.partner_id, self._session
            ):
                raise CheckException("Invalid session")
            attach(self._session, pid, req.login_ticket)
            self._profile_id = pid
            return
        if not data.verify_email(self._request.data.email, self._session):
            raise CheckException("The email is not existed")
        if not data.has_account_grant(
            self._request.data.email, self._request.data.password, self._session
        ):
            raise CheckException("The password is incorrect")
        self._profile_id = data.get_profile_id(
            self._request.data.email,
            self._request.data.password,
            self._request.data.nick,
            self._request.data.partner_id,
            self._session,
        )
        if self._profile_id is None:
            raise CheckException(f"No pid found with email{self._request.data.email}")

    def _result_construct(self) -> None:
        assert self._profile_id is not None
        if not game_auth.remote():
            from backends.services.client_sessions import attach

            attach(self._session, self._profile_id)
        self._result = CheckResult(profile_id=self._profile_id)


class NewUserHandler(HandlerBase):
    _request: NewUserRequest
    _result: NewUserResult
    response: NewUserResponse

    def _data_operate(self) -> None:
        # check if user exist
        self.user = data.get_user(self._request.data.email, self._session)
        req = self._request.data
        stored = self.user.account_grant if self.user else ""
        if self.user and is_managed(self._session, self.user.id):
            raise GPException("Account managed by a partner")
        if game_auth.remote():
            if self.user and not stored.startswith(game_auth.PREFIX):
                raise GPNewUserBadPasswordException()
            result = game_auth.redeem(
                req.email,
                "code",
                self._request.info.authenticator or "",
                stored,
                create_session=False,
            )
            if not result:
                raise GPNewUserBadPasswordException()
            if self.user is None:
                self._create_user(game_auth.marker(result["account_id"]))
        elif stored.startswith(game_auth.PREFIX) or req.password.startswith(
            game_auth.PREFIX
        ):
            raise GPNewUserBadPasswordException()
        elif self.user is None:
            if not req.grant_envelope or not req.password:
                raise GPNewUserBadPasswordException()
            self._create_user(req.password)
        elif not owns(req.password, stored):
            raise GPNewUserBadPasswordException()

        assert self.user
        assert isinstance(self.user.id, int)

        self.profile = data.get_profile(
            self.user.id, self._request.data.nick, self._session
        )
        if self.profile is None:
            self._create_profile()
        assert self.profile is not None
        assert isinstance(self.profile.id, int)
        self.subprofile = data.get_sub_profile(
            profile_id=self.profile.id,
            namespace_id=self._request.data.namespace_id,
            product_id=self._request.data.product_id,
            session=self._session,
        )
        if self.subprofile is None:
            self._create_subprofile()

    def _result_construct(self) -> None:
        assert self.user is not None
        assert isinstance(self.user.id, int)
        assert self.profile is not None
        assert isinstance(self.profile.id, int)
        self._result = NewUserResult(user_id=self.user.id, profile_id=self.profile.id)

    def _create_user(self, verifier: str) -> None:
        self.user = Users(
            email=self._request.data.email,
            account_grant=verifier,
            grant_envelope=self._request.data.grant_envelope,
            last_ip=self._request.info.client_ip,
            last_online=datetime.now(),
            created_date=datetime.now(),
        )
        data.insert(self._session, self.user)

    def _create_profile(self) -> None:
        assert self.user is not None
        assert isinstance(self.user.id, int)
        self.profile = Profiles(
            user_id=self.user.id,
            nick=self._request.data.nick,
        )
        data.insert(self._session, self.profile)

    def _create_subprofile(self) -> None:
        assert self.profile
        self.subprofile = SubProfiles(
            profile_id=self.profile.id,
            unique_nick=self._request.data.uniquenick,
            namespace_id=self._request.data.namespace_id,
            partner_id=self._request.data.partner_id,
            product_id=self._request.data.product_id,
            game_name=self._request.data.game_name,
            cd_key_enc=self._request.data.cd_key,
        )
        data.insert(self._session, self.subprofile)


class NicksHandler(HandlerBase):
    _request: NicksRequest
    _result: NicksResult
    response: NicksResponse

    def _data_operate(self) -> None:
        self.temp_list = data.get_nick_and_unique_nick_list(
            self._request.data.email,
            self._request.data.password,
            self._request.data.namespace_id,
            self._session,
        )
        self.result_data = []
        for nick, unique in self.temp_list:
            self.result_data.append(NickResultData(nick=nick, uniquenick=unique))

    def _result_construct(self) -> None:
        self._result = NicksResult(data=self.result_data)


class OthersHandler(HandlerBase):
    _request: OthersRequest
    _result: OthersResult
    response: OthersResponse

    def _data_operate(self) -> None:
        self._data: list = data.get_friend_info_list(
            self._request.data.profile_id,
            self._request.data.namespace_id,
            self._request.data.game_name,
            self._session,
        )

    def _result_construct(self) -> None:
        temp_list = []
        for item in self._data:
            temp_list.append(
                OthersResultData(
                    profile_id=item[0],
                    nick=item[1],
                    uniquenick=item[2],
                    lastname=item[3],
                    firstname=item[4],
                    user_id=item[5],
                    email=item[6],
                )
            )
        self._result = OthersResult(data=temp_list)


class OthersListHandler(HandlerBase):
    _request: OthersListRequest
    _result: OthersListResult
    response: OthersListResponse

    def _data_operate(self) -> None:
        self._data: list = data.get_matched_profile_info_list(
            self._request.data.profile_ids,
            self._request.data.namespace_id,
            self._session,
        )

    def _result_construct(self) -> None:
        temp = []
        for profile_id, uniquenick in self._data:
            temp.append(OthersListData(profile_id=profile_id, unique_nick=uniquenick))
        self._result = OthersListResult(data=temp)


# class PlayerMatchHandler(HandlerBase):
#     _request: playermatchrequest


class SearchHandler(HandlerBase):
    _request: SearchRequest
    _result: SearchResult
    response: SearchResponse

    def _data_operate(self) -> None:
        if self._request.data.request_type == SearchType.NICK_SEARCH:
            assert self._request.data.nick
            self._data = data.get_matched_info_by_nick(
                self._request.data.nick, self._session
            )
        elif self._request.data.request_type == SearchType.NICK_EMAIL_SEARCH:
            assert self._request.data.email
            assert self._request.data.nick
            self._data = data.get_matched_info_by_nick_and_email(
                self._request.data.nick, self._request.data.email, self._session
            )
        elif (
            self._request.data.request_type == SearchType.UNIQUENICK_NAMESPACEID_SEARCH
        ):
            assert self._request.data.uniquenick
            self._data = data.get_matched_info_by_uniquenick_and_namespaceid(
                self._request.data.uniquenick,
                self._request.data.namespace_id,
                self._session,
            )
        elif self._request.data.request_type == SearchType.EMAIL_SEARCH:
            assert self._request.data.email
            self._data = data.get_matched_info_by_email(
                self._request.data.email, self._session
            )
        else:
            raise GPException("search type invalid")

    def _result_construct(self) -> None:
        data = []
        for d in self._data:
            dd = SearchResultData(**d)
            data.append(dd)
        self._result = SearchResult(data=data)


class SearchUniqueHandler(HandlerBase):
    _request: SearchUniqueRequest
    _result: SearchUniqueResult
    response: SearchUniqueResponse

    def _data_operate(self) -> None:
        self._data = data.get_matched_info_by_uniquenick_and_namespaceids(
            self._request.data.uniquenick,
            self._request.data.namespace_ids,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = SearchUniqueResult(data=self._data)


class UniqueSearchHandler(HandlerBase):
    _request: UniqueSearchRequest
    _result: UniqueSearchResult
    response: UniqueSearchResponse

    def _data_operate(self) -> None:
        self._is_exist = data.is_uniquenick_exist(
            self._request.data.preferred_nick,
            self._request.data.namespace_id,
            self._request.data.game_name,
            self._session,
        )

    def _result_construct(self) -> None:
        self._result = UniqueSearchResult(
            is_uniquenick_exist=self._is_exist,
            preferred_nick=self._request.data.preferred_nick,
        )


class ValidHandler(HandlerBase):
    _request: ValidRequest
    _result: ValidResult
    response: ValidResponse

    def _data_operate(self) -> None:
        self._is_exist = data.is_email_exist(self._request.data.email, self._session)

    def _result_construct(self) -> None:
        self._result = ValidResult(is_account_valid=self._is_exist)
