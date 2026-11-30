"""Freeze the weighted feature screen for a particular marker print."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import calibration_reads, designs, relieff


def run(conn, code):
    marker = designs.draft(conn, code)
    result = relieff.screen(marker, calibration_reads.load(conn))
    return conn.execute(
        "INSERT INTO marker_screenings(marker,result) VALUES (%s,%s) RETURNING *", (code, Jsonb(result)),
    ).fetchone()


def get(conn, ident):
    row = conn.execute("SELECT * FROM marker_screenings WHERE id=%s", (ident,)).fetchone()
    if row is None:
        raise DomainError(404, "Marker screening not found")
    return row
