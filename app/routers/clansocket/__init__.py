from fastapi import APIRouter

from .batches import router as batches_router

router = APIRouter(prefix="/clansocket", tags=["clansocket"])
router.include_router(batches_router)
