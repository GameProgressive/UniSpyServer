from pydantic import BaseModel

import core.contracts.electronic_arts.fesl_commands as fnt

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


class GetEntitlementsRequest(fnt.GetEntitlementsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetEntitlementsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetEntitlementsRequest(**data_dict)
        return data


class GetEntitlementCountRequest(fnt.GetEntitlementCountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetEntitlementCountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetEntitlementCountRequest(**data_dict)
        return data


class HelloRequest(fnt.HelloRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "HelloRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = HelloRequest(**data_dict)
        return data


class GoodbyeRequest(fnt.GoodbyeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GoodbyeRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GoodbyeRequest(**data_dict)
        return data


class GetPingSitesRequest(fnt.GetPingSitesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetPingSitesRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetPingSitesRequest(**data_dict)
        return data


class GetTelemetryTokenRequest(fnt.GetTelemetryTokenRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetTelemetryTokenRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetTelemetryTokenRequest(**data_dict)
        return data


class LoginRequest(fnt.LoginRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LoginRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LoginRequest(**data_dict)
        return data


class GameSpyPreAuthRequest(fnt.GameSpyPreAuthRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GameSpyPreAuthRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GameSpyPreAuthRequest(**data_dict)
        return data


class GetPersonasRequest(fnt.GetPersonasRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetPersonasRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetPersonasRequest(**data_dict)
        return data


class LoginPersonaRequest(fnt.LoginPersonaRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "LoginPersonaRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = LoginPersonaRequest(**data_dict)
        return data


class GetAccountRequest(fnt.GetAccountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetAccountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetAccountRequest(**data_dict)
        return data


class EntitleGameRequest(fnt.EntitleGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EntitleGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EntitleGameRequest(**data_dict)
        return data


class EntitleUserRequest(fnt.EntitleUserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EntitleUserRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EntitleUserRequest(**data_dict)
        return data
