"""Durable ReliefF marker screening."""
from core.errors import DomainError
from domain.assessments import run as assess


def run(conn, kind, payload):
    if kind == "marker_screen":
        return assess(conn, payload["marker"])
    raise DomainError(422, "Unknown greenhouse plaque task")
