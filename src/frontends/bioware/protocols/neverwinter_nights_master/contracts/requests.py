from pydantic import BaseModel

import core.contracts.bioware.neverwinter_nights_master_requests as fnt

from ..abstractions.contracts import RequestBase


class NWMasterRequest(fnt.NWMasterRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "NWMasterRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = NWMasterRequest(**data_dict)
        return data
