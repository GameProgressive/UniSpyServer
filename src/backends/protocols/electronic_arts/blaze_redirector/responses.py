from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as BlazeRedirectorResult


class BlazeRedirectorResponse(DataResponse):
    result: BlazeRedirectorResult
