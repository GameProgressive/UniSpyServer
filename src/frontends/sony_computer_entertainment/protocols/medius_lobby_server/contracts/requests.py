from pydantic import BaseModel

import core.contracts.sony_computer_entertainment.medius_lobby_server_commands as fnt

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


class EndSessionRequest(fnt.EndSessionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EndSessionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EndSessionRequest(**data_dict)
        return data


class LogoutRequest(fnt.LogoutRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LogoutRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LogoutRequest(**data_dict)
        return data


class ChatRequest(fnt.ChatRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ChatRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ChatRequest(**data_dict)
        return data


class ListChannelsRequest(fnt.ListChannelsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListChannelsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListChannelsRequest(**data_dict)
        return data


class ListChannelsExtraRequest(fnt.ListChannelsExtraRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListChannelsExtraRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListChannelsExtraRequest(**data_dict)
        return data


class JoinChannelRequest(fnt.JoinChannelRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "JoinChannelRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = JoinChannelRequest(**data_dict)
        return data


class ListPlayersRequest(fnt.ListPlayersRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListPlayersRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListPlayersRequest(**data_dict)
        return data


class ListPlayersExtraRequest(fnt.ListPlayersExtraRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListPlayersExtraRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListPlayersExtraRequest(**data_dict)
        return data


class CreateGameRequest(fnt.CreateGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CreateGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CreateGameRequest(**data_dict)
        return data


class JoinGameRequest(fnt.JoinGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "JoinGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = JoinGameRequest(**data_dict)
        return data


class ReportGameRequest(fnt.ReportGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ReportGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ReportGameRequest(**data_dict)
        return data


class ListGamesRequest(fnt.ListGamesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListGamesRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListGamesRequest(**data_dict)
        return data


class ListGamesExtraRequest(fnt.ListGamesExtraRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListGamesExtraRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListGamesExtraRequest(**data_dict)
        return data


class CreateClanRequest(fnt.CreateClanRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CreateClanRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CreateClanRequest(**data_dict)
        return data


class GetMyClanRequest(fnt.GetMyClanRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetMyClanRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetMyClanRequest(**data_dict)
        return data


class GetClanRequest(fnt.GetClanRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetClanRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetClanRequest(**data_dict)
        return data


class GetPlayerRequest(fnt.GetPlayerRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetPlayerRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetPlayerRequest(**data_dict)
        return data


class ServerVersionRequest(fnt.ServerVersionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ServerVersionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ServerVersionRequest(**data_dict)
        return data


class LocationsRequest(fnt.LocationsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LocationsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LocationsRequest(**data_dict)
        return data


class GetPolicyRequest(fnt.GetPolicyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetPolicyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetPolicyRequest(**data_dict)
        return data


class FilterTextRequest(fnt.FilterTextRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "FilterTextRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = FilterTextRequest(**data_dict)
        return data


class Directory8E01Request(fnt.Directory8E01Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory8E01Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory8E01Request(**data_dict)
        return data


class Directory9601Request(fnt.Directory9601Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory9601Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory9601Request(**data_dict)
        return data


class Directory1101Request(fnt.Directory1101Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory1101Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory1101Request(**data_dict)
        return data


class Directory0B04Request(fnt.Directory0B04Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory0B04Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory0B04Request(**data_dict)
        return data


class Directory5001Request(fnt.Directory5001Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory5001Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory5001Request(**data_dict)
        return data


class Directory4E01Request(fnt.Directory4E01Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory4E01Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory4E01Request(**data_dict)
        return data


class DirectoryD601Request(fnt.DirectoryD601Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DirectoryD601Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DirectoryD601Request(**data_dict)
        return data


class Directory0F04Request(fnt.Directory0F04Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory0F04Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory0F04Request(**data_dict)
        return data


class Directory6401Request(fnt.Directory6401Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory6401Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory6401Request(**data_dict)
        return data


class Directory7A01Request(fnt.Directory7A01Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory7A01Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory7A01Request(**data_dict)
        return data


class Directory7E01Request(fnt.Directory7E01Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory7E01Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory7E01Request(**data_dict)
        return data


class Directory4C01Request(fnt.Directory4C01Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory4C01Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory4C01Request(**data_dict)
        return data


class DirectoryD201Request(fnt.DirectoryD201Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DirectoryD201Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DirectoryD201Request(**data_dict)
        return data


class Directory0D04Request(fnt.Directory0D04Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory0D04Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory0D04Request(**data_dict)
        return data


class DirectoryF101Request(fnt.DirectoryF101Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DirectoryF101Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DirectoryF101Request(**data_dict)
        return data


class Directory1204Request(fnt.Directory1204Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Directory1204Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Directory1204Request(**data_dict)
        return data
