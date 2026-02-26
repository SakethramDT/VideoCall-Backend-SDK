from fastapi import APIRouter, Depends

from app.api.deps import get_auth_context
from app.core.security.auth_context import AuthContext
from app.core.settings import settings
from app.core.turn.turn_service import TurnService

router = APIRouter(prefix="/ice", tags=["ice"])


@router.get("/credentials")
async def get_ice_credentials(
    room_id: str,
    auth: AuthContext = Depends(get_auth_context),
):
    """
    Return ICE servers with STUN first and TURN second.
    Browser will try direct/STUN path first, then relay via TURN when needed.
    """

    ice_servers: list[dict] = [
        {
            "urls": settings.stun_server_list,
        }
    ]

    # Add TURN after STUN when TURN is configured.
    if settings.turn_url and settings.turn_username_secret:
        turn_credentials = TurnService().generate_credentials(
            user_id=auth.external_user_id,
            room_id=room_id,
        )
        ice_servers.append(turn_credentials)

    return {
        "iceServers": ice_servers
    }
