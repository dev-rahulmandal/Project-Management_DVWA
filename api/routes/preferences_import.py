import base64
import pickle

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import require_auth

router = APIRouter()


class ImportRequest(BaseModel):
    data: str


@router.post("/api/preferences/import")
async def import_prefs(body: ImportRequest, user: dict = Depends(require_auth)):
    try:
        obj = pickle.loads(base64.b64decode(body.data))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"import_error: {exc}")
    return {"imported": True, "value": str(obj)[:200]}
