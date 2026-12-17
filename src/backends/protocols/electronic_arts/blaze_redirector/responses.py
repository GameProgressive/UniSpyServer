from backends.library.abstractions.contracts import DataResponse
from core.contracts.electronic_arts.blaze_redirector_results import (
    BlazeRedirectorResult,
)


class BlazeRedirectorResponse(DataResponse):
    result: BlazeRedirectorResult
