from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backends.library.abstractions.contracts import ErrorResponse
from backends.library.database.pg_orm import get_engine, init_database
from backends.protocols.dwc import storage as dwc
from backends.relay.lifecycle import managed_relay
from backends.routers import gateway
from backends.routers.common import partner_auth, services
from backends.routers.dwc.registry import router as dwc_router
from backends.routers.ea.registry import router as ea_router
from backends.routers.gamespy import (
    atlas,
    chat,
    game_stats,
    game_traffic_relay,
    gcdkey,
    natneg,
    presence_connection_manager,
    presence_search_player,
    query_report,
    sake_files,
    server_browser,
    web_services,
)
from backends.routers.sce.registry import router as sce_router
from backends.services.register import init_registry, leases
from core.exceptions.general import UniSpyException
from core.log_manager import LogManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs before FastAPI starts accepting requests
    init_database()
    init_registry()
    dwc.check_storage()
    try:
        async with managed_relay() as mode:
            app.state.relay_mode = mode
            yield
    finally:
        leases.close()
        get_engine().dispose()


app = FastAPI(lifespan=lifespan)
app.include_router(sce_router)
app.include_router(ea_router)
app.include_router(dwc_router)

app.include_router(services.router)
app.include_router(partner_auth.router)
app.include_router(gateway.router)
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
    # Validation errors include raw passwords, login proofs and partner tokens.
    str_error = "Invalid request"
    logger.error(str_error)
    err_resp = ErrorResponse(message=str_error, exception_name=type(exc).__name__)
    return JSONResponse(
        err_resp.model_dump(mode="json"), status_code=status.HTTP_400_BAD_REQUEST
    )


@app.exception_handler(Exception)
def general_exception_handler(_, exc: Exception):
    str_error = type(exc).__name__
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


if __name__ == "__main__":
    uvicorn.run("backends.routers.home:app", host="0.0.0.0", port=8080, reload=True)
