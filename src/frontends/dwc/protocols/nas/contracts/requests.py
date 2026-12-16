from pydantic import BaseModel

import core.contracts.dwc.nas_requests as fnt

from ..abstractions.contracts import RequestBase


class NASRequest(fnt.NASRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "NASRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = NASRequest(**data_dict)
        return data
