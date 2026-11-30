"""Compose bays, physical marker prints, accessibility reads and fitting."""
from fastapi import APIRouter

from domain import bed_routes, design_routes, mount_routes, read_routes

router = APIRouter()
for group in (bed_routes, design_routes, read_routes, mount_routes):
    router.include_router(group.router)
