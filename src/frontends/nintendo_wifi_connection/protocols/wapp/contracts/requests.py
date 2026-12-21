from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.wapp_requests as fnt

from ..abstractions.contracts import RequestBase


class WAPPRequest(fnt.WAPPRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "WAPPRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = WAPPRequest(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)
        return data
