from fastapi import APIRouter, Depends, Query

from ..auth import require_auth

router = APIRouter()


def _events(n: int) -> list[dict]:
    return [{"id": i, "type": "activity", "message": f"event {i}"} for i in range(n)]


@router.get("/api/events")
async def events(limit: int = Query(50), user: dict = Depends(require_auth)):
    return {"count": limit, "events": _events(limit)}
