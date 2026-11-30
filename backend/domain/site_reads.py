"""Record what on-site readers recognize with and without colour discrimination."""
from typing import Literal

from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import designs


class Read(BaseModel):
    reader: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    cohort: Literal["standard","reduced_colour"]
    conditions: Literal["dim","bright"]
    reported_symbol: designs.Symbol


def add(conn, code, body):
    designs.draft(conn, code)
    prior = conn.execute("SELECT cohort FROM marker_observations WHERE marker=%s AND reader=%s LIMIT 1",
                         (code, body.reader)).fetchone()
    if prior and prior["cohort"] != body.cohort:
        raise DomainError(409, "A reader's cohort cannot change between light conditions")
    return conn.execute(
        "INSERT INTO marker_observations(marker,reader,cohort,conditions,reported_symbol) VALUES(%s,%s,%s,%s,%s) RETURNING *",
        (code, body.reader, body.cohort, body.conditions, body.reported_symbol),
    ).fetchone()


def get(conn, code):
    return conn.execute(
        "SELECT * FROM marker_observations WHERE marker=%s ORDER BY cohort,conditions,reader", (code,),
    ).fetchall()


def require_readers(conn, marker):
    readouts = get(conn, marker["code"])
    needed = {(cohort, light) for cohort in ("standard","reduced_colour") for light in ("dim","bright")}
    recognized = {(r["cohort"],r["conditions"]) for r in readouts if r["reported_symbol"] == marker["symbol"]}
    if not needed <= recognized:
        raise DomainError(409, "Both reader cohorts must identify the symbol in dim and bright conditions")
