import core.contracts.presence_search_player.requests as fnt
from frontends.gamespy.library.gp_tickets import ticket_or_empty
from frontends.gamespy.library.extentions.registration import registration_fields
from frontends.gamespy.library.extentions.password_encoder import process_password

from ..abstractions.contracts import (
    RequestBase,
)
from ..aggregates.enums import (
    SearchType,
)


class CheckRequest(fnt.CheckRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "CheckRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        from core.configs import CONFIG

        data_dict["login_ticket"] = ticket_or_empty(
            data.request_dict.get("lt") or data.request_dict.get("loginticket", "")
        )
        data_dict["password"] = (
            process_password(data.request_dict)
            if CONFIG.frontend.deployment != "shared" or not data_dict["login_ticket"]
            else ""
        )
        data_dict["nick"] = data.request_dict["nick"]
        data_dict["email"] = data.request_dict["email"]
        data_dict["partner_id"] = data.request_dict.get("partner_id", 1)
        data = CheckRequest(**data_dict)
        return data


class NewUserRequest(fnt.NewUserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NewUserRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(registration_fields(data.request_dict))
        data = NewUserRequest(**data_dict)
        return data


class NicksRequest(fnt.NicksRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "NicksRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["password"] = process_password(data.request_dict)
        data_dict["email"] = data.request_dict["email"]
        if "pass" in data.request_dict.keys():
            data_dict["is_require_uniquenicks"] = False
        else:
            data_dict["is_require_uniquenicks"] = True
        data = NicksRequest(**data_dict)
        return data


class OthersListRequest(fnt.OthersListRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "OthersListRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["profile_ids"] = [
            int(opid) for opid in data.request_dict["opids"].strip("|").split("|")
        ]
        data = OthersListRequest(**data_dict)
        return data


class OthersRequest(fnt.OthersRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "OthersRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["game_name"] = data.request_dict["gamename"]
        data_dict["profile_id"] = int(data.request_dict["profileid"])

        data = OthersRequest(**data_dict)
        return data


class SearchRequest(fnt.SearchRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "SearchRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["skip_num"] = 0
        data_dict["subprofile_id"] = data.request_dict["sesskey"]
        data_dict["game_name"] = data.request_dict["gamename"]
        data_dict["profile_id"] = int(data.request_dict["profileid"])

        data_dict["partner_id"] = data.request_dict.get("partnerid", 0)
        data_dict["skip_num"] = data.request_dict.get("skip", 0)
        data_dict["uniquenick"] = data.request_dict.get("uniquenick")

        data_dict["firstname"] = data.request_dict.get("firstname")
        data_dict["lastname"] = data.request_dict.get("lastname")
        data_dict["icquin"] = data.request_dict.get("icquin")
        data_dict["nick"] = data.request_dict.get("nick")
        data_dict["email"] = data.request_dict.get("email")

        if data_dict["uniquenick"] and data.namespace_id:
            data_dict["request_type"] = SearchType.UNIQUENICK_NAMESPACEID_SEARCH
        elif data_dict["nick"] and data_dict["email"]:
            data_dict["request_type"] = SearchType.NICK_EMAIL_SEARCH
        elif data_dict["nick"]:
            data_dict["request_type"] = SearchType.NICK_SEARCH
        elif data_dict["email"]:
            data_dict["request_type"] = SearchType.EMAIL_SEARCH

        data = SearchRequest(**data_dict)
        return data


class SearchUniqueRequest(fnt.SearchUniqueRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "SearchUniqueRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["uniquenick"] = data.request_dict["uniquenick"]
        data_dict["namespace_ids"] = [
            int(namespace_id)
            for namespace_id in data.request_dict["namespaces"].lstrip(",").split(",")
        ]

        data = SearchUniqueRequest(**data_dict)
        return data


class UniqueSearchRequest(fnt.UniqueSearchRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "UniqueSearchRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["preferred_nick"] = data.request_dict["preferrednick"]
        data_dict["game_name"] = data.request_dict["gamename"]
        data = UniqueSearchRequest(**data_dict)
        return data


class ValidRequest(fnt.ValidRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "ValidRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["email"] = data.request_dict["email"]
        data = ValidRequest(**data_dict)
        return data


class PMatchRequest(fnt.PMatchRequest, RequestBase):
    @staticmethod
    def _parse_id(value: str) -> int:
        value = value.strip()
        if not value.isascii() or not value.isdigit() or len(value) > 10:
            raise ValueError("Invalid identifier")
        number = int(value)
        if number > 0xFFFFFFFF:
            raise ValueError("Invalid identifier")
        return number

    @staticmethod
    def gs_parse(raw_request: str) -> "PMatchRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        fields = data.request_dict
        game = fields.get("gamename", "").strip().lower()
        data_dict.update(
            actor_id=PMatchRequest._parse_id(fields.get("profileid", "")),
            product_id=PMatchRequest._parse_id(fields["productid"])
            if "productid" in fields
            else None,
            game_name="" if game == "none" else game,
        )
        data = PMatchRequest(**data_dict)
        return data


class ProfileListRequest(fnt.ProfileListRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "ProfileListRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        fields = data.request_dict
        data_dict.update(
            target_id=int(fields["searchprofileid"]),
            limit=int(fields.get("maxresults", "0")),
            ticket=ticket_or_empty(fields.get("lt") or fields.get("loginticket", "")),
        )
        data = ProfileListRequest(**data_dict)
        return data
