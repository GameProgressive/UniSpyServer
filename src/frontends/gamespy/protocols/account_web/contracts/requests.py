from pydantic import BaseModel

import core.contracts.gamespy.account_web_requests as fnt

from ..abstractions.contracts import RequestBase


class AccountWebRequest(fnt.AccountWebRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "AccountWebRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = AccountWebRequest(**data_dict)
        return data
