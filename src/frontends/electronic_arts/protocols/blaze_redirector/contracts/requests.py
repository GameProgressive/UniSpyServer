from pydantic import BaseModel

import core.contracts.electronic_arts.blaze_redirector_requests as fnt

from ..abstractions.contracts import RequestBase


class BlazeRedirectorRequest(fnt.BlazeRedirectorRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BlazeRedirectorRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BlazeRedirectorRequest(**data_dict)
        return data
