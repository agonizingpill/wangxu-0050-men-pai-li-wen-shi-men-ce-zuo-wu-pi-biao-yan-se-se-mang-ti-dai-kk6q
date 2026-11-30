"""Physical greenhouse bays and their crop batch records."""
from datetime import date

from pydantic import BaseModel, Field

from core.errors import DomainError


class Lot(BaseModel):
    batch: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    bay: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    crop_name: str = Field(min_length=2, max_length=100)
    registered_on: date


def find(conn, batch):
    row = conn.execute("SELECT * FROM crops WHERE batch=%s", (batch,)).fetchone()
    if row is None:
        raise DomainError(404, "Crop lot not registered")
    return row


def add(conn, body):
    return conn.execute(
        "INSERT INTO crops(batch,bay,crop_name,registered_on) VALUES (%s,%s,%s,%s) RETURNING *",
        (body.batch, body.bay, body.crop_name, body.registered_on),
    ).fetchone()


def lock_bay(conn, code):
    return conn.execute("SELECT * FROM bays WHERE code=%s FOR UPDATE", (code,)).fetchone()


def mount_map(conn):
    return conn.execute(
        "SELECT b.*,m.marker,m.physical_code,c.batch FROM bays b LEFT JOIN bay_mounts m ON b.code=m.bay "
        "LEFT JOIN marker_prints p ON p.code=m.marker LEFT JOIN crops c ON c.batch=p.batch ORDER BY b.code"
    ).fetchall()
