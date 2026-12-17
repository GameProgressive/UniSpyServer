from pydantic import BaseModel

import core.contracts.electronic_arts.theater_commands as fnt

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


class CreateGameRequest(fnt.CreateGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CreateGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CreateGameRequest(**data_dict)
        return data


class GetGameDataRequest(fnt.GetGameDataRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GetGameDataRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetGameDataRequest(**data_dict)
        return data


class UpdateGameRequest(fnt.UpdateGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UpdateGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UpdateGameRequest(**data_dict)
        return data


class EnterGameRequest(fnt.EnterGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EnterGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EnterGameRequest(**data_dict)
        return data


class UpdatePlayerRequest(fnt.UpdatePlayerRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UpdatePlayerRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UpdatePlayerRequest(**data_dict)
        return data


class PlayerEnterRequest(fnt.PlayerEnterRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PlayerEnterRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PlayerEnterRequest(**data_dict)
        return data


class PlayerLeaveRequest(fnt.PlayerLeaveRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PlayerLeaveRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PlayerLeaveRequest(**data_dict)
        return data


class EchoRequest(fnt.EchoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EchoRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EchoRequest(**data_dict)
        return data


class PingRequest(fnt.PingRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PingRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PingRequest(**data_dict)
        return data


class HandshakeRequest(fnt.HandshakeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "HandshakeRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = HandshakeRequest(**data_dict)
        return data


class UserRequest(fnt.UserRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UserRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UserRequest(**data_dict)
        return data
