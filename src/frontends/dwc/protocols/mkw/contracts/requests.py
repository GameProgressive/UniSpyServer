from pydantic import BaseModel

import core.contracts.dwc.mkw_requests as fnt

from ..abstractions.contracts import RequestBase


class MKWRaceRequest(fnt.MKWRaceRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "MKWRaceRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = MKWRaceRequest(**data_dict)
        return data
