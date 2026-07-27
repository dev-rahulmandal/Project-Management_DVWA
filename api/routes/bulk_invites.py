import secrets
from datetime import datetime, timedelta, timezone

import aiosqlite
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import require_admin
from ..db import get_db

router = APIRouter()
INVITE_TTL_DAYS = 7


class BulkInvite(BaseModel):
    emails: list[str]


async def _create_invites(db, org_id: int, emails: list[str]) -> list[str]:
    created = []
    for raw in emails:
        email = raw.strip().lower()
        if "@" not in email:
            continue
        async with db.execute(
            "SELECT 1 FROM users WHERE email = ? AND org_id = ?", (email, org_id)
        ) as c:
            if await c.fetchone():
                continue
        token = secrets.token_urlsafe(24)
        expires = (datetime.now(timezone.utc) + timedelta(days=INVITE_TTL_DAYS)).isoformat()
        await db.execute(
            "INSERT INTO invitations (org_id, email, role, token, expires_at) VALUES (?, ?, 'member', ?, ?)",
            (org_id, email, token, expires),
        )
        created.append(email)
    await db.commit()
    return created


@router.post("/api/org/invitations/bulk", status_code=201)
async def bulk_invite(
    body: BulkInvite,
    user: dict = Depends(require_admin),
    db: aiosqlite.Connection = Depends(get_db),
):
    created = await _create_invites(db, user["org_id"], body.emails)
    return {"created": created, "count": len(created)}
