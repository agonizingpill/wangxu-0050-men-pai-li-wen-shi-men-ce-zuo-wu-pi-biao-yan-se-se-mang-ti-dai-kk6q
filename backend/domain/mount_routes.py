"""Complete or query the greenhouse facility placard installation."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import mounting

router = APIRouter(prefix="/markers", tags=["Marker mounts"])


@router.post("/{code}/mount", status_code=201)
def mount(code: str, body: mounting.Mount, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return mounting.commit(conn, code, body, actor["username"])


@router.get("/{code}/mount")
def receipt(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return mounting.receipt(conn, code)
