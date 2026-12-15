from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.gamespy.game_status.statsmaster import render
from core.contracts.game_status.requests import StatisticsRequest

from backends.library.abstractions.contracts import RESPONSES_DEF, OKResponse, Response
from backends.protocols.gamespy.game_status.handlers import (
    AuthGameHandler,
    AuthPlayerHandler,
    GetPlayerDataHandler,
    GetProfileIdHandler,
    NewGameHandler,
    SetPlayerDataHandler,
    UpdateGameHandler,
)
from backends.protocols.gamespy.game_status.requests import (
    AuthGameRequest,
    AuthPlayerRequest,
    GetPlayerDataRequest,
    GetProfileIdRequest,
    NewGameRequest,
    SetPlayerDataRequest,
    UpdateGameRequest,
)
from backends.protocols.gamespy.game_status.response import (
    AuthGameResponse,
    AuthPlayerResponse,
    GetPlayerDataResponse,
    GetProfileIdResponse,
    SetPlayerDataResponse,
)
from backends.urls import GAMESTATUS

router = APIRouter(tags=["Game status"])


@router.post(f"{GAMESTATUS}/AuthGameHandler", responses=RESPONSES_DEF)
def auth_game(request: AuthGameRequest) -> AuthGameResponse:
    handler = AuthGameHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/AuthPlayerHandler", responses=RESPONSES_DEF)
def auth_player(request: AuthPlayerRequest) -> AuthPlayerResponse:
    handler = AuthPlayerHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/NewGameHandler", responses=RESPONSES_DEF)
def new_game(request: NewGameRequest) -> OKResponse:
    handler = NewGameHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/GetPlayerDataHandler", responses=RESPONSES_DEF)
def get_player_data(request: GetPlayerDataRequest) -> GetPlayerDataResponse:
    handler = GetPlayerDataHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/SetPlayerDataHandler", responses=RESPONSES_DEF)
def set_player_data(request: SetPlayerDataRequest) -> SetPlayerDataResponse:
    handler = SetPlayerDataHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/UpdateGameHandler", responses=RESPONSES_DEF)
def update_game(request: UpdateGameRequest) -> OKResponse:
    handler = UpdateGameHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/GetProfileIdHandler", responses=RESPONSES_DEF)
def get_profileid(request: GetProfileIdRequest) -> GetProfileIdResponse:
    handler = GetProfileIdHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{GAMESTATUS}/StatisticsHandler", response_class=PlainTextResponse)
def statistics(request: StatisticsRequest) -> str:
    with Session(get_engine()) as db:
        output = render(db, request.game, request.page, request.pid)
        if output is None:
            raise HTTPException(404, "No such statistics page")
        return output


if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    uvicorn.run(app, host="0.0.0.0", port=8080)
