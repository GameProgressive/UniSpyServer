from frontends.verification.certificate import authenticate
import core.contracts.web_services.requests as fnt
from frontends.gamespy.library.network.http_data import HttpData

from ..abstractions.contracts import RequestBase


class SubmissionRequest(fnt.SubmissionRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "SubmissionRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        authenticate(data_dict["request_dict"])
        data = SubmissionRequest(**data_dict)
        return data
