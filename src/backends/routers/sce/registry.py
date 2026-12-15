from fastapi import APIRouter

from .dme import router as dme
from .dnas import router as dnas
from .mas import router as mas
from .mls import router as mls
from .muis import router as muis
from .np import router as np
from .svo import router as svo

router = APIRouter()

router.include_router(muis)

router.include_router(mas)

router.include_router(mls)

router.include_router(dme)

router.include_router(dnas)

router.include_router(np)

router.include_router(svo)
