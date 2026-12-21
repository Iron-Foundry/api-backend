from fastapi import APIRouter

from ._osrs_cache import warm_osrs_caches as warm_osrs_caches
from .broadcasts import router as broadcasts_router
from .community_votes import router as community_votes_router
from .discord_reports import router as discord_reports_router
from .discord_setup import router as discord_setup_router
from .draft import router as draft_router
from .draft_picks import router as draft_picks_router
from .draft_subs import router as draft_subs_router
from .event_history import router as event_history_router
from .event_state import router as event_state_router
from .event_wom import router as event_wom_router
from .events import router as events_router
from .history import router as history_router
from .leaderboards import router as leaderboards_router
from .my_submissions import router as my_submissions_router
from .osrs_ref import router as osrs_ref_router
from .player_cards import router as player_cards_router
from .public import router as public_router
from .public_board import router as public_board_router
from .public_signups import router as public_signups_router
from .public_team import router as public_team_router
from .signup_list import router as signup_list_router
from .signup_staff import router as signup_staff_router
from .signups import router as signups_router
from .submission_credit import router as submission_credit_router
from .submission_list import router as submission_list_router
from .submission_review import router as submission_review_router
from .submissions import router as submissions_router
from .team_plan import router as team_plan_router
from .team_plan_staff import router as team_plan_staff_router
from .teams import router as teams_router
from .template_versions import router as template_versions_router
from .templates import router as templates_router
from .wom_competition import router as wom_competition_router

router = APIRouter(prefix="/frenzy", tags=["frenzy"])

# Public routes first
router.include_router(public_router)
router.include_router(public_board_router)
router.include_router(public_signups_router)
router.include_router(public_team_router)
router.include_router(player_cards_router)
router.include_router(community_votes_router)
router.include_router(leaderboards_router)
router.include_router(history_router)
router.include_router(event_history_router)
router.include_router(osrs_ref_router)
router.include_router(signups_router)
router.include_router(draft_picks_router)

# Admin routes
router.include_router(templates_router)
router.include_router(template_versions_router)
router.include_router(events_router)
router.include_router(event_state_router)
router.include_router(event_wom_router)
router.include_router(teams_router)
router.include_router(submission_list_router)
router.include_router(submissions_router)
router.include_router(submission_review_router)
router.include_router(submission_credit_router)
router.include_router(my_submissions_router)
router.include_router(team_plan_router)
router.include_router(team_plan_staff_router)
router.include_router(broadcasts_router)
router.include_router(signup_list_router)
router.include_router(signup_staff_router)
router.include_router(draft_router)
router.include_router(draft_subs_router)
router.include_router(discord_setup_router)
router.include_router(discord_reports_router)
router.include_router(wom_competition_router)
