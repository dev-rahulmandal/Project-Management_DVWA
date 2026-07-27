import aiosqlite
import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..db import get_db

router = APIRouter()


class LoginAttempt(BaseModel):
    email: str
    password: str


async def _verify(db, email: str, password: str) -> bool:
    async with db.execute(
        "SELECT password_hash FROM users WHERE email = ?", (email.strip().lower(),)
    ) as cur:
        row = await cur.fetchone()
    if row is None:
        return False
    try:
        return bcrypt.checkpw(password.encode(), row["password_hash"].encode())
    except ValueError:
        return False


@router.post("/api/auth/login-attempt")
async def login_attempt(
    body: LoginAttempt,
    db: aiosqlite.Connection = Depends(get_db),
):
    if await _verify(db, body.email, body.password):
        return {"ok": True}
    raise HTTPException(status_code=401, detail="invalid_credentials")
