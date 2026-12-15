from fastapi import APIRouter

from backends.library.abstractions.contracts import DataResponse, RequestBase
from backends.protocols.gamespy.web_services.atlas_statistics import statistics
from backends.urls import WEB_SERVICES
from core.contracts.web_services.altas.statistics import (
    StatisticsRequest,
    StatisticsResult,
)

router = APIRouter(tags=["ATLAS"])


class StatisticsEnvelope(RequestBase):
    data: StatisticsRequest


class StatisticsResponse(DataResponse):
    result: StatisticsResult


@router.post(f"{WEB_SERVICES}/StatisticsHandler")
def get_statistics(request: StatisticsEnvelope) -> StatisticsResponse:
    return StatisticsResponse(result=statistics(request.data))
