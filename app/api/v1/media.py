from fastapi import APIRouter, Depends

from app.api.deps import get_auth_context
from app.db.session import get_db_session
from app.repositories.media_repo import MediaRepository
from app.services.media_orchestrator import MediaOrchestrator
from app.core.security.auth_context import AuthContext
from app.core.settings import settings
from datetime import datetime, timedelta
from app.core.security.jwt import VideoJWTService
from jose import jwt
router = APIRouter(prefix="/media", tags=["media"])


@router.get("/rooms/{room_id}")
async def get_media_info(
    room_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db=Depends(get_db_session),
):
    orchestrator = MediaOrchestrator(
        repo=MediaRepository(db),
    )

    # region can later come from config / geo lookup
    return await orchestrator.get_media_info(
        room_id=room_id,
        region="ap-south-1",
        auth=auth,
    )
 