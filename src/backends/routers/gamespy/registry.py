from fastapi import APIRouter

from . import (
    atlas,
    chat,
    game_stats,
    cdkey,
    nat_negotiation,
    presence_connection_manager,
    presence_search_player,
    query_report,
    sake_files,
    server_browser,
    web_services,
)
from .account_envelope import router as account_envelope
from .account_web import router as account_web
from .arcade import router as arcade
from .bfmc import router as bfmc
from .brigades import router as brigades
from .direct2game import router as direct2game
from .patch_tracking import router as patch_tracking

router = APIRouter()

router.include_router(account_envelope)
router.include_router(patch_tracking)

router.include_router(arcade)

router.include_router(bfmc)

router.include_router(account_web)

router.include_router(brigades)

router.include_router(direct2game)
router.include_router(cdkey.router)
router.include_router(sake_files.router)
router.include_router(atlas.router)
router.include_router(chat.router)
router.include_router(game_stats.router)
router.include_router(nat_negotiation.router)
router.include_router(presence_connection_manager.router)
router.include_router(presence_search_player.router)
router.include_router(query_report.router)
router.include_router(server_browser.router)
router.include_router(web_services.router)
