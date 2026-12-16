from fastapi import APIRouter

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
    relay,
    sake_files,
    server_browser,
    web_services,
)

from .account_web import router as account_web
from .arcade import router as arcade
from .bfmc import router as bfmc
from .brigades import router as brigades
from .direct2game import router as direct2game
from .pt import router as pt

router = APIRouter()

router.include_router(pt)

router.include_router(arcade)

router.include_router(bfmc)

router.include_router(account_web)

router.include_router(brigades)

router.include_router(direct2game)
router.include_router(gcdkey.router)
router.include_router(sake_files.router)
router.include_router(atlas.router)
router.include_router(chat.router)
router.include_router(game_stats.router)
router.include_router(game_traffic_relay.router)
router.include_router(natneg.router)
router.include_router(presence_connection_manager.router)
router.include_router(presence_search_player.router)
router.include_router(query_report.router)
router.include_router(relay.router)
router.include_router(server_browser.router)
router.include_router(web_services.router)
