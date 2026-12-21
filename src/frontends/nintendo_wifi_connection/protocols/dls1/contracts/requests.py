from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.dls1_requests as fnt

from ..abstractions.contracts import RequestBase


class DLS1Request(fnt.DLS1Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DLS1Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DLS1Request(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)
        if data.asset is not None:
            data.asset_size = len(data.asset)
        return data
