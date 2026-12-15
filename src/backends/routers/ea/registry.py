from fastapi import APIRouter

from .blaze import router as blaze
from .cnc import router as cnc
from .crysis2 import router as crysis2
from .fesl import router as fesl
from .mangler import router as mangler
from .theater import router as theater

router = APIRouter()

router.include_router(fesl)

router.include_router(theater)

router.include_router(cnc)

router.include_router(mangler)

router.include_router(crysis2)

router.include_router(blaze)
