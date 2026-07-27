import hashlib
import hmac
import json
import secrets

import aiosqlite
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..auth import require_auth
from ..config import config
from ..db import get_db

router = APIRouter()

DELIVER_TIMEOUT = 5.0
KNOWN_EVENTS = {"order.paid", "task.created", "member.invited"}
CREDIT_EVENTS = {"invoice.paid", "payment.succeeded"}


def sign_body(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def inbound_sig_valid(body: bytes, signature: str | None) -> bool:
    if not signature:
        return False
    expected = sign_body(config.WEBHOOK_INBOUND_SECRET, body)
    return hmac.compare_digest(signature, expected)


async def apply_billing_event(db, payload: dict) -> int:
    org_id = int(payload["orgId"])
    if payload.get("event") in CREDIT_EVENTS:
        await db.execute(
            "UPDATE organizations SET credit_balance = credit_balance + ? WHERE id = ?",
            (int(payload.get("credits", 0)), org_id),
        )
    await db.commit()
    async with db.execute(
        "SELECT credit_balance FROM organizations WHERE id = ?", (org_id,)
    ) as cur:
        row = await cur.fetchone()
    return row["credit_balance"] if row else 0


def _mask(secret: str) -> str:
    return secret[:8] + "..." if len(secret) > 8 else "..."


class WebhookCreate(BaseModel):
    url: str
    events: list[str] = []


async def _get_owned(db, webhook_id: int, org_id: int) -> dict:
    async with db.execute(
        "SELECT * FROM webhooks WHERE id = ? AND org_id = ?", (webhook_id, org_id)
    ) as cur:
        row = await cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    return dict(row)


async def _deliver(url: str, secret: str, payload: dict) -> dict:
    import json
    body = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json", "X-VF-Signature": sign_body(secret, body)}
    async with httpx.AsyncClient(timeout=DELIVER_TIMEOUT, follow_redirects=False) as client:
        r = await client.post(url, content=body, headers=headers)
    return {"status": r.status_code, "responseBody": r.text[:2048]}


@router.post("/api/webhooks", status_code=201)
async def create_webhook(
    body: WebhookCreate,
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    events = " ".join(e for e in body.events if e in KNOWN_EVENTS)
    secret = "whk_" + secrets.token_urlsafe(24)
    cur = await db.execute(
        "INSERT INTO webhooks (org_id, created_by_id, url, events, secret) "
        "VALUES (?, ?, ?, ?, ?)",
        (user["org_id"], user["id"], body.url, events, secret),
    )
    await db.commit()
    return {"id": cur.lastrowid, "url": body.url, "events": events.split(), "secret": secret}


@router.get("/api/webhooks")
async def list_webhooks(
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT * FROM webhooks WHERE org_id = ? ORDER BY id DESC", (user["org_id"],)
    ) as cur:
        rows = await cur.fetchall()
    return {"webhooks": [{
        "id": r["id"], "url": r["url"], "events": (r["events"] or "").split(),
        "active": bool(r["active"]), "secret": _mask(r["secret"]),
    } for r in rows]}


@router.delete("/api/webhooks/{webhook_id}")
async def delete_webhook(
    webhook_id: int,
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    await _get_owned(db, webhook_id, user["org_id"])
    await db.execute("DELETE FROM webhooks WHERE id = ?", (webhook_id,))
    await db.commit()
    return {"ok": True}


@router.post("/api/webhooks/{webhook_id}/test")
async def test_webhook(
    webhook_id: int,
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    wh = await _get_owned(db, webhook_id, user["org_id"])
    try:
        return await _deliver(wh["url"], wh["secret"], {"event": "ping", "webhookId": webhook_id})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"delivery_failed: {exc}")


@router.post("/api/webhooks/inbound/billing")
async def inbound_billing(
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
):
    body = await request.body()
    sig = request.headers.get("X-VF-Signature")

    if sig and not inbound_sig_valid(body, sig):
        raise HTTPException(status_code=401, detail="invalid_signature")

    try:
        payload = json.loads(body)
        payload["orgId"] = int(payload["orgId"])
        payload["credits"] = int(payload.get("credits", 0))
    except (json.JSONDecodeError, KeyError, ValueError, TypeError):
        raise HTTPException(status_code=400, detail="bad_payload")

    balance = await apply_billing_event(db, payload)
    return {"ok": True, "creditBalance": balance}
