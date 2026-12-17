from pydantic import BaseModel

import core.contracts.sony_computer_entertainment.np_commands as fnt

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


class BindAddressRequest(fnt.BindAddressRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BindAddressRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BindAddressRequest(**data_dict)
        return data


class LogoutRequest(fnt.LogoutRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LogoutRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LogoutRequest(**data_dict)
        return data


class LoginRequest(fnt.LoginRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LoginRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LoginRequest(**data_dict)
        return data


class CreateAccountRequest(fnt.CreateAccountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CreateAccountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CreateAccountRequest(**data_dict)
        return data


class AddFriendRequest(fnt.AddFriendRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AddFriendRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AddFriendRequest(**data_dict)
        return data


class RemoveFriendRequest(fnt.RemoveFriendRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "RemoveFriendRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = RemoveFriendRequest(**data_dict)
        return data


class BlockUserRequest(fnt.BlockUserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BlockUserRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BlockUserRequest(**data_dict)
        return data


class UnblockUserRequest(fnt.UnblockUserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UnblockUserRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UnblockUserRequest(**data_dict)
        return data


class ListServersRequest(fnt.ListServersRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListServersRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListServersRequest(**data_dict)
        return data


class ListWorldsRequest(fnt.ListWorldsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ListWorldsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ListWorldsRequest(**data_dict)
        return data


class GetPeerAddressRequest(fnt.GetPeerAddressRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetPeerAddressRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetPeerAddressRequest(**data_dict)
        return data


class GetTicketRequest(fnt.GetTicketRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetTicketRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetTicketRequest(**data_dict)
        return data


class UnsupportedRequest(fnt.UnsupportedRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UnsupportedRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UnsupportedRequest(**data_dict)
        return data


class InvalidRequest(fnt.InvalidRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "InvalidRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = InvalidRequest(**data_dict)
        return data
