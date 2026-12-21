from socket import inet_ntoa

from pydantic import Field

import core.contracts.server_browser.v2.requests as fnt

from ..abstractions.contracts import (
    AdHocRequestBase,
    RequestBase,
)
from ..aggregates.enums import (
    CommandName,
    ServerListUpdateOption,
)
from ..aggregates.exceptions import (
    SBException,
)


class ServerListRequest(fnt.ServerListRequest, RequestBase):
    client_challenge: str = Field(exclude=True)
    update_option: ServerListUpdateOption = Field(exclude=True)

    @staticmethod
    def gs_parse(raw_request: bytes) -> "ServerListRequest":
        data = RequestBase.gs_parse(raw_request)
        data.command_name = CommandName(raw_request[2])
        if data.command_name != CommandName.SERVER_LIST_REQUEST:
            raise SBException("raw request is not valid server list request")
        data_dict = data.model_dump()

        data_dict["request_version"] = int(raw_request[2])
        data_dict["protocol_version"] = int(raw_request[3])
        data_dict["encoding_version"] = int(raw_request[4])
        data_dict["game_version"] = int.from_bytes(raw_request[5:9], "little")

        remain_data = raw_request[9:]
        dev_game_name_index = remain_data.index(0)
        data_dict["dev_game_name"] = remain_data[:dev_game_name_index].decode()

        remain_data = remain_data[dev_game_name_index + 1 :]
        game_name_index = remain_data.index(0)
        data_dict["game_name"] = remain_data[:game_name_index].decode()

        remain_data = remain_data[game_name_index + 1 :]
        data_dict["client_challenge"] = remain_data[:8].decode()

        remain_data = remain_data[8:]
        filter_index = remain_data.index(0)
        from ...filters import parse_filter
        from ...geolocation import lookup

        data_dict["conditions"] = parse_filter(remain_data[:filter_index].decode())
        data_dict["country_fields"] = lookup(data_dict["conditions"])
        remain_data = remain_data[filter_index + 1 :]

        keys_index = remain_data.index(0)
        data_dict["keys"] = [
            key for key in remain_data[:keys_index].decode().split("\\") if key
        ]
        remain_data = remain_data[keys_index + 1 :]

        if len(remain_data) < 4:
            raise SBException("Missing update flags")
        byte_update_options = remain_data[:4]
        data_dict["update_option"] = ServerListUpdateOption(
            int.from_bytes(byte_update_options)
        )
        remain_data = remain_data[4:]
        data_dict["source_ip"] = None
        if data_dict["update_option"] & ServerListUpdateOption.ALTERNATE_SOURCE_IP:
            data_dict["source_ip"] = inet_ntoa(remain_data[:4])
            remain_data = remain_data[4:]
        data_dict["max_servers"] = None
        if data_dict["update_option"] & ServerListUpdateOption.LIMIT_RESULT_COUNT:
            if len(remain_data) != 4:
                raise SBException("The max number of server is incorrect.")
            data_dict["max_servers"] = int.from_bytes(remain_data, "little")
        if data_dict["update_option"] & ServerListUpdateOption.PUSH_UPDATES:
            from .results import PUSH_KEYS

            data_dict["extra_keys"] = [key for key, _ in PUSH_KEYS]
        data = ServerListRequest(**data_dict)
        return data


class ClientMessageRequest(fnt.ClientMessageRequest, RequestBase):
    # Override the legacy ASCII byte fallback for arbitrary client payloads.
    model_config = fnt.ClientMessageRequest.model_config

    @staticmethod
    def gs_parse(raw_request: bytes) -> "ClientMessageRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        if len(raw_request) < 9:
            raise SBException("Incomplete message destination")
        data_dict["game_server_ip"] = inet_ntoa(raw_request[3:7])
        data_dict["game_server_port"] = int.from_bytes(
            raw_request[7:9], byteorder="big"
        )
        data_dict["message"] = raw_request[9:]
        data = ClientMessageRequest(**data_dict)
        return data


class ServerInfoRequest(fnt.ServerInfoRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes) -> "ServerInfoRequest":
        data = AdHocRequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ServerInfoRequest(**data_dict)
        return data
