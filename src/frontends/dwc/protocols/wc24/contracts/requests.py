from pydantic import BaseModel

import core.contracts.dwc.wc24_requests as fnt

from ..abstractions.contracts import RequestBase


class WiiConnect24Request(fnt.WiiConnect24Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "WiiConnect24Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = WiiConnect24Request(**data_dict)
        return data
