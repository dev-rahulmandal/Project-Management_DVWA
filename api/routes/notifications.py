import jinja2
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import require_auth

router = APIRouter()

_unsafe_env = jinja2.Environment()

_WAF_BLOCK = ("__", "globals", "popen", "system", "subprocess", "import",
              "builtins", "class", "mro", "subclasses", "getattr")


def _waf_blocked(template: str) -> bool:
    low = template.lower()
    return any(tok in low for tok in _WAF_BLOCK)


class TemplateRequest(BaseModel):
    template: str


def _context(user: dict) -> dict:
    return {"name": user["full_name"], "orgId": user["org_id"]}


@router.post("/api/notifications/preview")
async def preview(body: TemplateRequest, user: dict = Depends(require_auth)):
    if _waf_blocked(body.template):
        raise HTTPException(status_code=403, detail="forbidden")
    try:
        rendered = _unsafe_env.from_string(body.template).render(**_context(user))
    except Exception as exc:  # noqa: BLE001 - surface render errors to the caller
        raise HTTPException(status_code=400, detail=f"render_error: {exc}")
    return {"preview": rendered}
