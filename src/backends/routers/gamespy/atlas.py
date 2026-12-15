from fastapi import APIRouter

from backends.protocols.gamespy.web_services.handlers import StatisticsHandler
from backends.protocols.gamespy.web_services.requests import StatisticsEnvelope
from backends.protocols.gamespy.web_services.responses import StatisticsResponse
from backends.urls import WEB_SERVICES

router = APIRouter(tags=["ATLAS"])


@router.post(f"{WEB_SERVICES}/StatisticsHandler")
def get_statistics(request: StatisticsEnvelope) -> StatisticsResponse:
    handler = StatisticsHandler(request)
    handler.handle()
    return handler.response
