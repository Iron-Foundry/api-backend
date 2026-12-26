from fastapi import APIRouter

from .banners import router as banners_router
from .channels import router as channels_router
from .discord_events import router as discord_events_router
from .discord_sync import router as discord_sync_router
from .events import router as events_router

router = APIRouter(prefix="/calendar", tags=["calendar"])
router.include_router(events_router)
router.include_router(banners_router)
router.include_router(channels_router)
router.include_router(discord_events_router)
router.include_router(discord_sync_router)
