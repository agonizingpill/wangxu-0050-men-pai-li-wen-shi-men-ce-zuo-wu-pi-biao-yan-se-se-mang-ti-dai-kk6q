"""Collect and inspect greenhouse label readability evidence."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import designs, site_reads

router = APIRouter(prefix="/markers", tags=["Reading checks"])


@router.get("/{code}/reads")
def readings(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        designs.row(conn, code)
        return site_reads.get(conn, code)


@router.post("/{code}/reads", status_code=201)
def check(code: str, body: site_reads.Read, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return site_reads.add(conn, code, body)
