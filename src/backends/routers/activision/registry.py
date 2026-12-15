from fastapi import APIRouter

from .th import router as th

router = APIRouter()

router.include_router(th)
