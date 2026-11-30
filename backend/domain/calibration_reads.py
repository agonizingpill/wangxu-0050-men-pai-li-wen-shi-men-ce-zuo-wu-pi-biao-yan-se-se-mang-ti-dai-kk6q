"""Build a reference corpus for shape and contrast feature selection."""
from pydantic import Field

from domain.designs import FEATURES, Measurements


class Reference(Measurements):
    serial: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    recognized: bool


def add(conn, sample):
    return conn.execute(
        "INSERT INTO calibration_reads(serial,texture,contrast,shape_separation,ink_saturation,recognized) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (sample.serial, sample.texture, sample.contrast, sample.shape_separation, sample.ink_saturation, sample.recognized),
    ).fetchone()


def load(conn):
    return conn.execute("SELECT * FROM calibration_reads ORDER BY serial").fetchall()


def features(item):
    return [item[name] for name in FEATURES]
