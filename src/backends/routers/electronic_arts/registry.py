from fastapi import APIRouter

from .blaze_redirector import router as blaze_redirector
from .command_and_conquer import router as command_and_conquer
from .crysis_2 import router as crysis_2
from .fesl import router as fesl
from .command_and_conquer_mangler import router as command_and_conquer_mangler
from .theater import router as theater

router = APIRouter()

router.include_router(fesl)

router.include_router(theater)

router.include_router(command_and_conquer)

router.include_router(command_and_conquer_mangler)

router.include_router(crysis_2)

router.include_router(blaze_redirector)
