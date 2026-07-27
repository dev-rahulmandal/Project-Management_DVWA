import ipaddress
import socket
from urllib.parse import urlparse

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import require_auth
from ..db import get_db

router = APIRouter()


def _host_is_blocked(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return True  # unresolvable or IDNA-invalid host: treat as blocked (fail closed)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
            return True
    return False


class AvatarPreviewRequest(BaseModel):
    url: str


@router.post("/api/avatar/preview")
async def avatar_preview(
    body: AvatarPreviewRequest,
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT id FROM organizations WHERE id = ?", (user["org_id"],)
    ) as cur:
        if await cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="not_found")

    parsed = urlparse(body.url)

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="invalid_url")

    if _host_is_blocked(parsed.hostname):
        raise HTTPException(status_code=400, detail="blocked_target")

    return {"ok": True, "host": parsed.hostname}
