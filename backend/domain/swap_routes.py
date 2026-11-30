"""Register, trial and sign an adjacent-bay placard exchange."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import swaps

router = APIRouter(prefix="/swaps", tags=["Placard swaps"])


@router.post("", status_code=201)
def open_swap(body: swaps.Create, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return swaps.create(conn, body, actor["username"])


@router.get("/{ident}")
def detail(ident: int, _actor=Depends(allow())):
    with transaction() as conn:
        return swaps.get(conn, ident)


@router.post("/{ident}/reads", status_code=201)
def paired_read(ident: int, body: swaps.PairedRead, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return swaps.add_read(conn, ident, body, actor["username"])


@router.post("/{ident}/sign", status_code=201)
def sign(ident: int, body: swaps.SignOff, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return swaps.sign(conn, ident, body, actor["username"])
