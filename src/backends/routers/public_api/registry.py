from fastapi import APIRouter

from .service import router as service

router = APIRouter()

router.include_router(service)
