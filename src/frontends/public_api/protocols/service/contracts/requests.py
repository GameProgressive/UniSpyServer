from pydantic import BaseModel

import core.contracts.public_api.service_requests as fnt

from ..abstractions.contracts import RequestBase


class CatalogRequest(fnt.CatalogRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CatalogRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CatalogRequest(**data_dict)
        return data
