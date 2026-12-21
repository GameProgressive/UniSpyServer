from fastapi import APIRouter, Query, WebSocket

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.protocols.gamespy.query_report.broker import get_manager, launch_brocker
from backends.protocols.gamespy.query_report.handlers import (
    AvaliableHandler,
    HeartbeatHandler,
    HeartbeatHandlerV1,
    KeepAliveHandler,
)
from backends.protocols.gamespy.query_report.requests import (
    AvaliableRequest,
    ChallengeRequest,
    EchoRequest,
    HeartBeatRequest,
    HeartbeatRequestV1,
    KeepAliveRequest,
)
from backends.protocols.gamespy.query_report.responses import QueryReportAck
from backends.urls import QUERY_REPORT

router = APIRouter(lifespan=launch_brocker, tags=["Query report"])


@router.websocket(f"{QUERY_REPORT}/ws")
async def websocket_endpoint(ws: WebSocket, server_id: str = Query(...)):
    if ws.scope.get("event_ack"):
        from backends.library.networks.event_listener import forward_events
        from backends.protocols.gamespy.query_report.broker import (
            TOPIC,
            ForwardedMessage,
        )

        def check(payload):
            if (
                str(ForwardedMessage.model_validate_json(payload).target_server_id)
                != server_id
            ):
                raise ValueError("Not a recipient")

        await forward_events(ws, TOPIC, check)
        return
    await get_manager().accept_websocket(ws, server_id)


@router.post(f"{QUERY_REPORT}/HeartbeatHandler", responses=RESPONSES_DEF)
def heartbeat(request: HeartBeatRequest) -> QueryReportAck:
    handler = HeartbeatHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{QUERY_REPORT}/ChallengeHanler", responses=RESPONSES_DEF)
def challenge(request: ChallengeRequest) -> QueryReportAck:
    raise NotImplementedError()


@router.post(f"{QUERY_REPORT}/AvailableHandler", responses=RESPONSES_DEF)
def available(request: AvaliableRequest) -> QueryReportAck:
    handler = AvaliableHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{QUERY_REPORT}/EchoHandler", responses=RESPONSES_DEF)
def echo(request: EchoRequest) -> QueryReportAck:
    raise NotImplementedError()


@router.post(f"{QUERY_REPORT}/KeepAliveHandler", responses=RESPONSES_DEF)
def keep_alive(request: KeepAliveRequest) -> QueryReportAck:
    handler = KeepAliveHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{QUERY_REPORT}/LegacyHeartbeatHandler", responses=RESPONSES_DEF)
def legacy_heartbeat(request: HeartbeatRequestV1) -> QueryReportAck:
    handler = HeartbeatHandlerV1(request)
    handler.handle()
    return handler.response


if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    uvicorn.run(app, host="0.0.0.0", port=8080)
