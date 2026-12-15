from fastapi import APIRouter

from .content import router as content

router = APIRouter()

router.include_router(content)
