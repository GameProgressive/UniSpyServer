from fastapi import APIRouter

from .dme import router as dme
from .dynamic_network_authentication_system import (
    router as dynamic_network_authentication_system,
)
from .medius_authentication_server import router as medius_authentication_server
from .medius_lobby_server import router as medius_lobby_server
from .medius_universe_information_server import (
    router as medius_universe_information_server,
)
from .np import router as np
from .svo import router as svo

router = APIRouter()

router.include_router(medius_universe_information_server)

router.include_router(medius_authentication_server)

router.include_router(medius_lobby_server)

router.include_router(dme)

router.include_router(dynamic_network_authentication_system)

router.include_router(np)

router.include_router(svo)
