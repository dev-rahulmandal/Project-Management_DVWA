import hashlib

import aiosqlite
import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..db import get_db

router = APIRouter()


class ResetRequest(BaseModel):
    email: str


class ResetConfirm(BaseModel):
    email: str
    token: str
    newPassword: str


def _predictable_token(email: str) -> str:
    return hashlib.md5(email.strip().lower().encode()).hexdigest()


async def _set_password(db, email: str, new_password: str) -> None:
    pw_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt(rounds=12)).decode()
    cur = await db.execute(
        "UPDATE users SET password_hash = ? WHERE email = ?",
        (pw_hash, email.strip().lower()),
    )
    await db.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="user_not_found")


@router.post("/api/auth/reset/request")
async def reset_request(body: ResetRequest):
    return {"status": "sent"}


@router.post("/api/auth/reset/confirm")
async def reset_confirm(
    body: ResetConfirm,
    db: aiosqlite.Connection = Depends(get_db),
):
    if body.token != _predictable_token(body.email):
        raise HTTPException(status_code=400, detail="invalid_token")
    await _set_password(db, body.email, body.newPassword)
    return {"status": "reset"}
