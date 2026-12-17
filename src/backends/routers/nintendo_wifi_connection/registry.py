from fastapi import APIRouter

from .dls1 import router as dls1
from .game_stats_2 import router as game_stats_2
from .pokemon_game_sync import router as pokemon_game_sync
from .pokemon_global_trade_station import router as pokemon_global_trade_station
from .mario_kart_wii import router as mario_kart_wii
from .nintendo_authentication_server import router as nintendo_authentication_server
from .pokemon_plaza import router as pokemon_plaza
from .pokemon_global_terminal import router as pokemon_global_terminal
from .pokemon_validation import router as pokemon_validation
from .wapp import router as wapp
from .wii_connect_24 import router as wii_connect_24

router = APIRouter()

router.include_router(nintendo_authentication_server)

router.include_router(game_stats_2)

router.include_router(dls1)

router.include_router(wapp)

router.include_router(wii_connect_24)

router.include_router(mario_kart_wii)

router.include_router(pokemon_global_trade_station)

router.include_router(pokemon_plaza)

router.include_router(pokemon_validation)

router.include_router(pokemon_game_sync)

router.include_router(pokemon_global_terminal)
