import os
import sys

from fastapi import APIRouter

from ..config import config

router = APIRouter()


@router.get("/api/debug/config", include_in_schema=False)
async def debug_config():
    return {
        "jwtSecret":     config.JWT_SECRET,
        "jwtIssuer":     config.JWT_ISSUER,
        "dbPath":        str(config.DB_PATH),
        "webOrigin":     config.WEB_ORIGIN,
        "pythonVersion": sys.version.split()[0],
        "env": {
            k: v for k, v in os.environ.items()
            if k.startswith(("JWT_", "DATABASE_", "SESSION_"))
        },
    }
