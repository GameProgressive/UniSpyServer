from pydantic import BaseModel

import core.contracts.sony_computer_entertainment.medius_universe_information_server_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(fnt.ConnectRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ConnectRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ConnectRequest(**data_dict)
        return data


class DisconnectRequest(fnt.DisconnectRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DisconnectRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DisconnectRequest(**data_dict)
        return data


class KeepAliveRequest(fnt.KeepAliveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "KeepAliveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = KeepAliveRequest(**data_dict)
        return data


class AuthorizeRequest(fnt.AuthorizeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AuthorizeRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AuthorizeRequest(**data_dict)
        return data


class EchoRequest(fnt.EchoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EchoRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EchoRequest(**data_dict)
        return data


class GetUniverseInformationRequest(fnt.GetUniverseInformationRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetUniverseInformationRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetUniverseInformationRequest(**data_dict)
        return data


class GetStatsRequest(fnt.GetStatsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetStatsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetStatsRequest(**data_dict)
        return data


class UpdateStatsRequest(fnt.UpdateStatsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UpdateStatsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UpdateStatsRequest(**data_dict)
        return data


class GetAccountRequest(fnt.GetAccountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetAccountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetAccountRequest(**data_dict)
        return data


class FindAccountRequest(fnt.FindAccountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "FindAccountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = FindAccountRequest(**data_dict)
        return data


class GetLeaderboardRequest(fnt.GetLeaderboardRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetLeaderboardRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetLeaderboardRequest(**data_dict)
        return data


class GetClanRequest(fnt.GetClanRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetClanRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetClanRequest(**data_dict)
        return data


class GetClanMembersRequest(fnt.GetClanMembersRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetClanMembersRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetClanMembersRequest(**data_dict)
        return data


class AnnouncementsRequest(fnt.AnnouncementsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AnnouncementsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AnnouncementsRequest(**data_dict)
        return data


class UniverseStatusRequest(fnt.UniverseStatusRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UniverseStatusRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UniverseStatusRequest(**data_dict)
        return data


class UnknownResourceRequest(fnt.UnknownResourceRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UnknownResourceRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UnknownResourceRequest(**data_dict)
        return data
