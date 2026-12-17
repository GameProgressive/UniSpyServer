from fastapi import APIRouter

from .tony_hawk import router as tony_hawk

router = APIRouter()

router.include_router(tony_hawk)
