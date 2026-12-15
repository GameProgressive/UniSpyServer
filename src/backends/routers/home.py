from contextlib import asynccontextmanager
from ipaddress import IPv4Address
from uuid import UUID

import uvicorn
from backends.library.utils.misc import check_public_ip
from backends.relay.lifecycle import managed_relay
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backends.library.abstractions.contracts import ErrorResponse
from backends.library.database.pg_orm import get_engine, init_database
from backends.routers.gamespy import (
    atlas,
    chat,
    game_stats,
    game_traffic_relay,
    gcdkey,
    sake_files,
    natneg,
    presence_connection_manager,
    presence_search_player,
    query_report,
    server_browser,
    web_services,
)
from backends.services.register import (
    init_registry,
    leases,
    list_services,
    register_services,
    unregister,
)
from core.configs import ServerConfig
from core.exceptions.general import UniSpyException
from core.log_manager import LogManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs before FastAPI starts accepting requests
    init_database()
    init_registry()
    try:
        async with managed_relay() as mode:
            app.state.relay_mode = mode
            yield
    finally:
        leases.close()
        get_engine().dispose()


app = FastAPI(lifespan=lifespan)

app.include_router(gcdkey.router)
app.include_router(sake_files.router)
app.include_router(atlas.router)
app.include_router(chat.router)
app.include_router(game_stats.router)
app.include_router(game_traffic_relay.router)
app.include_router(natneg.router)
app.include_router(presence_connection_manager.router)
app.include_router(presence_search_player.router)
app.include_router(query_report.router)
app.include_router(server_browser.router)
app.include_router(web_services.router)

logger = LogManager.create("backend")


@app.exception_handler(UniSpyException)
def unispy_exception_handler(_, exc: UniSpyException):
    str_error = exc.message
    logger.error(exc.message)
    err_resp = ErrorResponse(
        message=str_error,
        exception_name=type(exc).__name__,
        exception_data=exc.__dict__,
    )
    return JSONResponse(err_resp.model_dump(mode="json"), status_code=450)


@app.exception_handler(RequestValidationError)
def validation_exception_handler(_, exc: RequestValidationError):
    str_error = str(exc.args)
    logger.error(str_error)
    err_resp = ErrorResponse(message=str_error, exception_name=type(exc).__name__)
    return JSONResponse(
        err_resp.model_dump(mode="json"), status_code=status.HTTP_400_BAD_REQUEST
    )


@app.exception_handler(Exception)
def general_exception_handler(_, exc: Exception):
    str_error = str(exc)
    if len(str_error) == 0:
        str_error = exc.__class__.__name__
    logger.error(str_error)
    err_resp = ErrorResponse(message=str_error, exception_name=type(exc).__name__)
    return JSONResponse(
        err_resp.model_dump(mode="json"),
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


@app.get("/health/live")
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def readiness():
    try:
        init_database()
        leases.ping()
    except (SQLAlchemyError, RedisError):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}


@app.get("/services")
def services():
    return list_services()


@app.post("/")
@app.post("/services/register")
@app.post("/services/heartbeat")
def home(request: Request, config: ServerConfig, instance: UUID | None = None) -> dict:
    assert request.client is not None
    check_public_ip(request.client.host, config.listening_address)
    return register_services(config, request.client.host, instance or config.server_id)


@app.post("/services/unregister")
def remove_service(request: Request, config: ServerConfig, instance: UUID):
    assert request.client is not None
    check_public_ip(request.client.host, config.listening_address)
    return {
        "removed": unregister(
            config.server_id, config.server_name, instance, config.protocol
        )
    }


class RegisterRequest(BaseModel):
    server_id: UUID
    client_ip: IPv4Address


@app.post("/token")
def get_auth_token(request: RegisterRequest):
    pass


if __name__ == "__main__":
    uvicorn.run("backends.routers.home:app", host="0.0.0.0", port=8080, reload=True)
