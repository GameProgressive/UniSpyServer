import asyncio
from backends.services import deployment, client_sessions, local_identity
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backends.library.abstractions.contracts import ErrorResponse
from backends.library.database.pg_orm import get_engine, init_database
from backends.protocols.nintendo_wifi_connection import storage as nintendo_storage
from backends.routers.activision.registry import router as activision_router
from backends.routers.bioware.registry import router as bioware_router
from backends.routers.common import partner_auth, relay, services
from backends.routers.electronic_arts.registry import router as electronic_arts_router
from backends.routers.gamespy.registry import router as gamespy_router
from backends.routers.nintendo_wifi_connection.registry import (
    router as nintendo_wifi_connection_router,
)
from backends.routers.public_api.registry import router as public_api_router
from backends.routers.sony_computer_entertainment.registry import (
    router as sony_computer_entertainment_router,
)
from backends.routers.team17.registry import router as team17_router
from backends.services.frontend_auth import FrontendAuth, require_listener
from backends.services.register import init_registry
from core.exceptions.general import UniSpyException
from core.log_manager import LogManager
from core.settings import runtime_options


async def maintain():
    from core.configs import CONFIG

    while True:
        await asyncio.sleep(CONFIG.backend.authentication.heartbeat_interval)
        try:
            await asyncio.to_thread(client_sessions.maintenance)
        except Exception as exc:
            logger.error(f"Identity maintenance failed ({type(exc).__name__})")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs before FastAPI starts accepting requests
    with Session(get_engine()) as session:
        init_registry(session)
    nintendo_storage.check_storage()
    await asyncio.to_thread(deployment.initialize)
    logger.info(
        f"Backend cluster {deployment.provider.id} instance {deployment.provider.instance}"
    )
    task = asyncio.create_task(maintain())
    try:
        # Only the direct-mode selection policy belongs to the API.
        app.state.relay_mode = runtime_options.get("UNISPY_NATNEG_MODE")
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        get_engine().dispose()


app = FastAPI(lifespan=lifespan, dependencies=[Depends(require_listener)])
app.add_middleware(FrontendAuth)
app.post("/identity/local")(local_identity.enroll)
app.post("/identity/sign-out")(client_sessions.sign_out)
app.post("/identity/player-check")(client_sessions.require_user)
app.include_router(public_api_router)
app.include_router(team17_router)
app.include_router(activision_router)
app.include_router(bioware_router)
app.include_router(gamespy_router)
app.include_router(sony_computer_entertainment_router)
app.include_router(electronic_arts_router)
app.include_router(nintendo_wifi_connection_router)

app.include_router(services.router)
app.include_router(relay.router)
app.include_router(partner_auth.router)


logger = LogManager.create("backend")


@app.exception_handler(UniSpyException)
def unispy_exception_handler(_, exc: UniSpyException):
    str_error = exc.message
    logger.error(exc.message)
    err_resp = ErrorResponse(
        message=str_error,
        exception_name=type(exc).__name__,
        exception_data=exc.to_dict(),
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


from backends.services.requests import HealthRequest


@app.post("/health/live")
@app.post("/health")
def health(body: HealthRequest) -> dict[str, str]:
    return {"status": "ok"}


@app.post("/health/ready")
def readiness(body: HealthRequest):
    try:
        init_database()
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}


if __name__ == "__main__":
    from backends.server import main

    main()
