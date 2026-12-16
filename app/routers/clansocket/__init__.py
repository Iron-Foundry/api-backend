from fastapi import APIRouter

from .batches import router as batches_router
from .final_stats import router as final_stats_router

router = APIRouter(prefix="/clansocket", tags=["clansocket"])
router.include_router(batches_router)
router.include_router(final_stats_router)
