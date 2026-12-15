from fastapi import APIRouter

from .dls1 import router as dls1
from .gamestats2 import router as gamestats2
from .gamesync import router as gamesync
from .gts import router as gts
from .mkw import router as mkw
from .nas import router as nas
from .plaza import router as plaza
from .terminal import router as terminal
from .vldt import router as vldt
from .wapp import router as wapp
from .wc24 import router as wc24

router = APIRouter()

router.include_router(nas)

router.include_router(gamestats2)

router.include_router(dls1)

router.include_router(wapp)

router.include_router(wc24)

router.include_router(mkw)

router.include_router(gts)

router.include_router(plaza)

router.include_router(vldt)

router.include_router(gamesync)

router.include_router(terminal)
