from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_auth_context
from app.core.security.auth_context import AuthContext
from app.core.security.policies import enforce_permission
from app.db.session import get_db_session
from app.repositories.chat_repo import ChatRepository
from app.repositories.participant_repo import ParticipantRepository
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/rooms/{room_id}/messages")
async def get_room_messages(
    room_id: str,
    before: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db=Depends(get_db_session),
):
    enforce_permission(auth.permissions, "room:join")

    service = ChatService(
        chat_repo=ChatRepository(db),
        participant_repo=ParticipantRepository(db),
    )

    try:
        await service.ensure_room_membership(
            room_id=room_id,
            user_id=auth.external_user_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    items = await service.get_history(
        tenant_id=auth.tenant_id,
        room_id=room_id,
        before=before,
        limit=limit,
    )
    return {"items": items}
