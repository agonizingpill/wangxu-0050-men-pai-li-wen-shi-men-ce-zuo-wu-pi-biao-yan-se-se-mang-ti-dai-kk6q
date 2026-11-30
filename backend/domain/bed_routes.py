"""Seeded greenhouse bays and intake of changing crop batches."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import beds

router = APIRouter(tags=["Greenhouse bays"])


@router.get("/bays")
def map_bays(_actor=Depends(allow())):
    with transaction() as conn:
        return beds.mount_map(conn)


@router.post("/crops", status_code=201)
def add(body: beds.Lot, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return beds.add(conn, body)


@router.get("/crops/{batch}")
def crop(batch: str, _actor=Depends(allow())):
    with transaction() as conn:
        return beds.find(conn, batch)
