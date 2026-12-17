from pydantic import BaseModel

import core.contracts.sony_computer_entertainment.medius_authentication_server_commands as fnt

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


class BeginSessionRequest(fnt.BeginSessionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BeginSessionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BeginSessionRequest(**data_dict)
        return data


class ConfirmSessionRequest(fnt.ConfirmSessionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ConfirmSessionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ConfirmSessionRequest(**data_dict)
        return data


class ServerVersionRequest(fnt.ServerVersionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ServerVersionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ServerVersionRequest(**data_dict)
        return data


class GetMyAddressRequest(fnt.GetMyAddressRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetMyAddressRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetMyAddressRequest(**data_dict)
        return data


class CreateAccountRequest(fnt.CreateAccountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CreateAccountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CreateAccountRequest(**data_dict)
        return data


class LoginRequest(fnt.LoginRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LoginRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LoginRequest(**data_dict)
        return data


class LogoutRequest(fnt.LogoutRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LogoutRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LogoutRequest(**data_dict)
        return data


class EndSessionRequest(fnt.EndSessionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EndSessionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EndSessionRequest(**data_dict)
        return data
