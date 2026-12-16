from pydantic import BaseModel

import core.contracts.gamespy.brigades_requests as fnt

from ..abstractions.contracts import RequestBase


class BrigadesRequest(fnt.BrigadesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BrigadesRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BrigadesRequest(**data_dict)
        return data
