from fastapi import APIRouter, Query
from fastapi.responses import RedirectResponse

router = APIRouter()


@router.get("/api/auth/continue")
async def auth_continue(next_url: str = Query(alias="next")):
    return RedirectResponse(next_url, status_code=307)
