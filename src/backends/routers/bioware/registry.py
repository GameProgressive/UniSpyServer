from fastapi import APIRouter

from .nwmaster import router as nwmaster

router = APIRouter()

router.include_router(nwmaster)
