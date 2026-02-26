from fastapi import APIRouter, Depends

from app.core.config.models import VideoSDKConfig
from app.api.deps import get_sdk_config

router = APIRouter()


@router.get("/health")
def health_check(
    config: VideoSDKConfig = Depends(get_sdk_config),
):
    return {
        "status": "ok",
        "environment": config.global_config.environment,
        "tenant": config.tenant_config.tenant_id,
    }
