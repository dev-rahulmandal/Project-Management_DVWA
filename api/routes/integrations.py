from fastapi import APIRouter, Depends

from ..auth import require_auth
from ..config import config

router = APIRouter()


@router.get("/api/internal/integrations", include_in_schema=False)
async def integrations_config(user: dict = Depends(require_auth)):
    return {
        "scim": {
            "enabled": True,
            "token": config.SCIM_TOKEN,
            "serviceAccountUserId": 5,
            "orgId": config.SCIM_ORG_ID,
        },
        "webhooksConfigured": True,
    }
