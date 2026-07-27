import re

from fastapi import APIRouter, Depends, HTTPException
import aiosqlite
from ..auth import require_auth
from ..db import get_db

router = APIRouter()

_SQLI_WAF = re.compile(r"\bor\b|--|/\*|;|\bunion\s+all\b", re.IGNORECASE)


def present(row) -> dict:
    return {
        "id":          row["id"],
        "orgId":       row["org_id"],
        "name":        row["name"],
        "description": row["description"],
        "status":      row["status"],
    }


@router.get("/api/projects/search")
async def search_projects(
    q: str,
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    if _SQLI_WAF.search(q):
        raise HTTPException(status_code=403, detail="forbidden")
    sql = (
        "SELECT id, org_id, name, description, status FROM projects "
        f"WHERE org_id = {user['org_id']} AND name LIKE '%{q}%'"
    )
    async with db.execute(sql) as cur:
        rows = await cur.fetchall()
    return {"results": [present(r) for r in rows]}


@router.get("/api/reporting/task-summary")
async def task_summary(
    user: dict = Depends(require_auth),
    db: aiosqlite.Connection = Depends(get_db),
):
    org_id = user["org_id"]
    async with db.execute(
        "SELECT report_group_by FROM organizations WHERE id = ?", (org_id,)
    ) as cur:
        row = await cur.fetchone()
    group_by = row["report_group_by"] if row and row["report_group_by"] else "status"

    query = (
        f"SELECT {group_by} AS segment, COUNT(*) AS total FROM tasks "
        f"WHERE org_id = {org_id} AND deleted_at IS NULL GROUP BY {group_by}"
    )
    async with db.execute(query) as cur:
        rows = await cur.fetchall()

    return {"summary": [{"segment": r["segment"], "total": r["total"]} for r in rows]}
