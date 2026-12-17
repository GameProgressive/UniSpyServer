from backends.library.abstractions.contracts import DataResponse
from core.contracts.electronic_arts.command_and_conquer_mangler_results import (
    CNCManglerResult,
)


class CNCManglerResponse(DataResponse):
    result: CNCManglerResult
