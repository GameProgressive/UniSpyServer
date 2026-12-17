from fastapi import APIRouter

from .neverwinter_nights_master import router as neverwinter_nights_master

router = APIRouter()

router.include_router(neverwinter_nights_master)
