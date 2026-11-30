"""Serialize actual bay mounts with replacement witnesses and current design screens."""
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import assessments, beds, designs, site_reads


class Mount(BaseModel):
    screening: int = Field(gt=0)
    replace_marker: str | None = Field(default=None,pattern=r"^[A-Z0-9-]{3,30}$")
    physical_code: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    registration: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")


def commit(conn, code, body, actor):
    candidate = designs.row(conn, code)
    lot = beds.find(conn, candidate["batch"])
    beds.lock_bay(conn, lot["bay"])
    candidate = designs.draft(conn, code)
    if actor == candidate["created_by"]:
        raise DomainError(409, "Marker mounting requires independent facility sign-off")
    review = assessments.get(conn, body.screening)
    if review["marker"] != code or not review["result"]["eligible"]:
        raise DomainError(409, "Mounting requires an eligible screen for exactly this print")
    site_reads.require_readers(conn, candidate)
    occupant = conn.execute("SELECT marker FROM bay_mounts WHERE bay=%s", (lot["bay"],)).fetchone()
    previous = occupant["marker"] if occupant else None
    if previous != body.replace_marker:
        raise DomainError(409, "Bay is occupied or the removal code does not identify the current label")
    if previous:
        conn.execute("UPDATE marker_prints SET state='retired' WHERE code=%s", (previous,))
    conn.execute("UPDATE marker_prints SET state='active' WHERE code=%s", (code,))
    conn.execute(
        "INSERT INTO bay_mounts(bay,marker,physical_code) VALUES (%s,%s,%s) ON CONFLICT(bay) DO UPDATE SET "
        "marker=EXCLUDED.marker,physical_code=EXCLUDED.physical_code", (lot["bay"], code, body.physical_code),
    )
    return conn.execute(
        "INSERT INTO mount_receipts(marker,bay,removed_marker,screening,registration,signed_by) "
        "VALUES(%s,%s,%s,%s,%s,%s) RETURNING *",
        (code, lot["bay"], previous, body.screening, body.registration, actor),
    ).fetchone()


def receipt(conn, code):
    result = conn.execute("SELECT * FROM mount_receipts WHERE marker=%s", (code,)).fetchone()
    if result is None:
        raise DomainError(404, "Mount receipt not found")
    return result
