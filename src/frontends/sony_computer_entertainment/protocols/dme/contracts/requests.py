from pydantic import BaseModel

import core.contracts.sony_computer_entertainment.dme_commands as fnt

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


class EchoRequest(fnt.EchoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EchoRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EchoRequest(**data_dict)
        return data


class AdmitServerRequest(fnt.AdmitServerRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AdmitServerRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AdmitServerRequest(**data_dict)
        return data


class AdmitPlayerRequest(fnt.AdmitPlayerRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AdmitPlayerRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AdmitPlayerRequest(**data_dict)
        return data


class ReadyRequest(fnt.ReadyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ReadyRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ReadyRequest(**data_dict)
        return data


class ReadyRequireRequest(fnt.ReadyRequireRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ReadyRequireRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ReadyRequireRequest(**data_dict)
        return data


class ReadyTcpRequest(fnt.ReadyTcpRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ReadyTcpRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ReadyTcpRequest(**data_dict)
        return data


class SetReceiveFlagRequest(fnt.SetReceiveFlagRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "SetReceiveFlagRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = SetReceiveFlagRequest(**data_dict)
        return data


class BroadcastRequest(fnt.BroadcastRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BroadcastRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BroadcastRequest(**data_dict)
        return data


class UnicastRequest(fnt.UnicastRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UnicastRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UnicastRequest(**data_dict)
        return data


class MulticastRequest(fnt.MulticastRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "MulticastRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = MulticastRequest(**data_dict)
        return data


class EndGameRequest(fnt.EndGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EndGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EndGameRequest(**data_dict)
        return data


class StartGameRequest(fnt.StartGameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "StartGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = StartGameRequest(**data_dict)
        return data


class BeginGameSessionRequest(fnt.BeginGameSessionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BeginGameSessionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BeginGameSessionRequest(**data_dict)
        return data


class AddressProbeRequest(fnt.AddressProbeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AddressProbeRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AddressProbeRequest(**data_dict)
        return data


class BindAddressRequest(fnt.BindAddressRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BindAddressRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BindAddressRequest(**data_dict)
        return data


class EchoDatagramRequest(fnt.EchoDatagramRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "EchoDatagramRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = EchoDatagramRequest(**data_dict)
        return data


class BroadcastDatagramRequest(fnt.BroadcastDatagramRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BroadcastDatagramRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BroadcastDatagramRequest(**data_dict)
        return data


class UnicastDatagramRequest(fnt.UnicastDatagramRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "UnicastDatagramRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = UnicastDatagramRequest(**data_dict)
        return data


class MulticastDatagramRequest(fnt.MulticastDatagramRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "MulticastDatagramRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = MulticastDatagramRequest(**data_dict)
        return data
