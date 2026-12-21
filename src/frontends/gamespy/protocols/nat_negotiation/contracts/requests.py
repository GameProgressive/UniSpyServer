import socket
import struct
from socket import inet_ntoa

import core.contracts.nat_negotiation.requests as fnt
import frontends.gamespy.library.abstractions.contracts as lib

from ..abstractions.contracts import (
    CommonRequestBase,
    RawRequest,
    RequestBase,
    require_datagram,
)


class AddressCheckRequest(fnt.AddressCheckRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "AddressCheckRequest":
        data = CommonRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AddressCheckRequest(**data_dict)
        return data


class PingRequest(fnt.PingRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "PingRequest":
        raw_request = require_datagram(raw_request)
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["ip"] = socket.inet_ntoa(raw_request[12:16])
        data_dict["port"] = int.from_bytes(raw_request[16:18])
        data_dict["got_your_data"] = bool(raw_request[18])
        data_dict["is_finished"] = bool(raw_request[19])

        data = PingRequest(**data_dict)

        return data


class ConnectAckRequest(fnt.ConnectAckRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "ConnectAckRequest":
        raw_request = require_datagram(raw_request)
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["client_index"] = raw_request[13]
        data = ConnectAckRequest(**data_dict)
        return data


class ConnectRequest(fnt.ConnectRequest, RequestBase):
    __doc__ = fnt.ConnectRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "ConnectRequest":
        data = CommonRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ConnectRequest(**data_dict)
        return data


class ErtAckRequest(fnt.ErtAckRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "ErtAckRequest":
        data = CommonRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ErtAckRequest(**data_dict)
        return data


class InitRequest(fnt.InitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "InitRequest":
        raw_request = require_datagram(raw_request)
        data = CommonRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        ip_bytes = raw_request[15:19]
        port_bytes = raw_request[19:21][::-1]
        data_dict["private_port"] = struct.unpack("H", port_bytes)[0]
        data_dict["private_ip"] = inet_ntoa(ip_bytes)
        data_dict.update(game_name=None)
        if len(raw_request) > 21 and raw_request[-1] == 0:
            game_name_bytes = raw_request[21:-1]
            decoded_game_name = game_name_bytes.decode("ascii").replace("\x00", "")

            if len(decoded_game_name) != 0:
                data_dict["game_name"] = decoded_game_name

        data = InitRequest(**data_dict)

        return data


class NatifyRequest(fnt.NatifyRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "NatifyRequest":
        data = CommonRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = NatifyRequest(**data_dict)
        return data


class PreInitRequest(fnt.PreInitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "PreInitRequest":
        raw_request = require_datagram(raw_request)
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["client_index"] = raw_request[12]
        data_dict["state"] = int(raw_request[13])
        data_dict["target_cookie"] = int.from_bytes(raw_request[14:18])

        data = PreInitRequest(**data_dict)

        return data


class ReportRequest(fnt.ReportRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "ReportRequest":
        raw_request = require_datagram(raw_request)
        data = CommonRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["is_nat_success"] = False if raw_request[14] == 0 else True
        data_dict["nat_type"] = raw_request[15]
        data_dict["mapping_scheme"] = raw_request[17]

        end_index = raw_request[23:].index(0)
        data_dict["game_name"] = raw_request[23 : 23 + end_index].decode("ascii")

        from core.contracts.nat_negotiation.enums import NatPortType

        if data.port_type == NatPortType.GP:
            data_dict["fallback_port"] = NatPortType.NN1
        data = ReportRequest(**data_dict)

        return data


class GameTrafficRequest(fnt.GameTrafficRequest, RequestBase):
    """Opaque game payload. Cookie is resolved from the bound socket, never from game bytes."""

    @staticmethod
    def gs_parse(raw_request: RawRequest) -> "GameTrafficRequest":
        raw_request = require_datagram(raw_request)
        from ..aggregates.enums import CommandName

        # The socket already identified game traffic. It has no NATNEG header.
        data = lib.RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(command_name=CommandName.RELAY_MSG, version=0, cookie=0)
        data = GameTrafficRequest(**data_dict)
        return data
