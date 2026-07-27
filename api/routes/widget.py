from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()


def _payload() -> dict:
    return {"orgName": "Northwind Systems", "seats": 25, "plan": "pro"}


@router.get("/api/widget/config")
async def widget_config(request: Request):
    origin = request.headers.get("origin", "")
    resp = JSONResponse(_payload())
    if origin:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Credentials"] = "true"
    return resp
