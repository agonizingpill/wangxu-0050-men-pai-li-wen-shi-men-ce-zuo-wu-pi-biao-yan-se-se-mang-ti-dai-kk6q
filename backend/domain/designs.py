"""Marker versions and immutable physical design measurements."""
from typing import Literal, Annotated

from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import beds

Unit = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
FEATURES = ("texture", "contrast", "shape_separation", "ink_saturation")
Symbol = Literal["circle", "triangle", "stripe", "cross"]


class Measurements(BaseModel):
    texture: Unit
    contrast: Unit
    shape_separation: Unit
    ink_saturation: Unit


class Print(Measurements):
    code: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    symbol: Symbol


def row(conn, code, *, lock=False):
    sql = "SELECT * FROM marker_prints WHERE code=%s"
    result = conn.execute(sql + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if result is None:
        raise DomainError(404, "Printed marker not found")
    return result


def draft(conn, code):
    result = row(conn, code, lock=True)
    if result["state"] != "draft":
        raise DomainError(409, "Only draft marker prints accept additional evidence")
    return result


def issue(conn, batch, body, actor):
    beds.find(conn, batch)
    return conn.execute(
        "INSERT INTO marker_prints(code,batch,symbol,texture,contrast,shape_separation,ink_saturation,created_by) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (body.code, batch, body.symbol, body.texture, body.contrast, body.shape_separation, body.ink_saturation, actor),
    ).fetchone()
