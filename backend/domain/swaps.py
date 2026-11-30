"""Exchange the printed graphics of two adjacent greenhouse bays as one step.

Changing one bay at a time makes both bays momentarily carry the same symbol,
so the two placards are screened together, trialled together and signed
together.  Each new placard keeps labelling its own bay's batch but adopts the
other bay's symbol, which is exactly the collision a one-at-a-time change
cannot avoid.  The signed receipt is idempotent on its registration: a dropped
connection can retry without installing anything twice.
"""
from typing import Literal

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import relieff
from domain.calibration_reads import load as load_reference
from domain.designs import Symbol

COHORTS = ("standard", "reduced_colour")
LIGHTS = ("dim", "bright")
REQUIRED_TRIALS = {(cohort, light) for cohort in COHORTS for light in LIGHTS}
VARIANTS = ("with_ink", "without_ink")
Code = Field(pattern=r"^[A-Z0-9-]{3,30}$")


class Create(BaseModel):
    first_bay: str = Code
    second_bay: str = Code
    first_marker: str = Code
    second_marker: str = Code


class PairedRead(BaseModel):
    reader: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    cohort: Literal["standard", "reduced_colour"]
    conditions: Literal["dim", "bright"]
    masked: bool = True
    first_batch: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    first_symbol: Symbol
    second_batch: str = Field(pattern=r"^[A-Z0-9-]{3,30}$")
    second_symbol: Symbol


class SignOff(BaseModel):
    registration: str = Code
    first_physical_code: str = Code
    second_physical_code: str = Code
    # The signer confirms both original placards are still physically present.
    removed_first: str = Code
    removed_second: str = Code


# --------------------------------------------------------------------------- helpers

def _locked_bays(conn, codes):
    """Lock bay rows in code order so concurrent writers cannot deadlock."""
    rows = conn.execute(
        "SELECT * FROM bays WHERE code = ANY(%s) ORDER BY code FOR UPDATE", (sorted(codes),),
    ).fetchall()
    if len(rows) != len(set(codes)):
        raise DomainError(404, "Greenhouse bay is not registered")
    return {row["code"]: row for row in rows}


def _locked_markers(conn, codes):
    rows = conn.execute(
        "SELECT * FROM marker_prints WHERE code = ANY(%s) ORDER BY code FOR UPDATE", (sorted(codes),),
    ).fetchall()
    if len(rows) != len(set(codes)):
        raise DomainError(404, "Printed marker not found")
    return {row["code"]: row for row in rows}


def _adjacent(first, second):
    if first["greenhouse"] != second["greenhouse"]:
        raise DomainError(409, "A swap needs both placards in the same greenhouse")
    try:
        gap = abs(int(first["mounting_slot"]) - int(second["mounting_slot"]))
    except (TypeError, ValueError):
        raise DomainError(422, "Mounting slots must be numbered to prove adjacency") from None
    if gap != 1:
        raise DomainError(409, "The two bays are not adjacent mounting slots")


def _occupant(conn, bay):
    return conn.execute("SELECT marker FROM bay_mounts WHERE bay=%s FOR UPDATE", (bay,)).fetchone()


def _same_lot(conn, marker, previous, bay):
    if marker["batch"] != previous["batch"]:
        raise DomainError(409, "Each new placard must keep labelling its own bay's batch")
    lot = conn.execute("SELECT bay FROM crops WHERE batch=%s", (previous["batch"],)).fetchone()
    if lot is None or lot["bay"] != bay:
        raise DomainError(409, "The current placard's batch is not registered to that bay")


# --------------------------------------------------------------------------- create

def create(conn, body, actor):
    if body.first_bay == body.second_bay:
        raise DomainError(422, "A swap needs two distinct bays")
    if body.first_marker == body.second_marker:
        raise DomainError(422, "A swap needs two distinct new placards")
    bays = _locked_bays(conn, (body.first_bay, body.second_bay))
    first, second = bays[body.first_bay], bays[body.second_bay]
    _adjacent(first, second)

    first_seat = _occupant(conn, body.first_bay)
    second_seat = _occupant(conn, body.second_bay)
    if first_seat is None or second_seat is None:
        raise DomainError(409, "Both bays must already carry a placard to exchange")
    old_first, old_second = first_seat["marker"], second_seat["marker"]

    markers = _locked_markers(conn, (body.first_marker, body.second_marker, old_first, old_second))
    new_first, new_second = markers[body.first_marker], markers[body.second_marker]
    previous_first, previous_second = markers[old_first], markers[old_second]

    if new_first["state"] != "draft" or new_second["state"] != "draft":
        raise DomainError(409, "New placards must still be drafts")
    _same_lot(conn, new_first, previous_first, body.first_bay)
    _same_lot(conn, new_second, previous_second, body.second_bay)
    if previous_first["symbol"] == previous_second["symbol"]:
        raise DomainError(409, "The two current placards already share a symbol")
    if new_first["symbol"] != previous_second["symbol"] or new_second["symbol"] != previous_first["symbol"]:
        raise DomainError(409, "The two new placards must exchange the current graphics")

    # One reference corpus snapshot feeds all four screens.
    reference = load_reference(conn)
    bound, digests = [], set()
    for marker in (new_first, new_second):
        for variant in VARIANTS:
            result = relieff.screen(marker, reference, variant=variant)
            if not result["eligible"]:
                raise DomainError(
                    409,
                    f"{marker['code']} fails the {variant} screen "
                    f"({result['neighborhood_vote']:.2f} < {result['threshold']:.2f})",
                )
            digests.add(result["training_sha256"])
            ident = conn.execute(
                "INSERT INTO marker_screenings(marker,result,variant) VALUES(%s,%s,%s) RETURNING id",
                (marker["code"], Jsonb(result), variant),
            ).fetchone()["id"]
            bound.append((marker["code"], variant, ident))
    if len(digests) != 1:
        raise DomainError(409, "The four screens did not share one reference corpus")

    swap = conn.execute(
        "INSERT INTO marker_swaps(greenhouse,first_bay,second_bay,first_marker,second_marker,"
        "first_old,second_old,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (first["greenhouse"], body.first_bay, body.second_bay, body.first_marker, body.second_marker,
         old_first, old_second, actor),
    ).fetchone()
    for marker, variant, ident in bound:
        conn.execute(
            "INSERT INTO swap_screenings(swap,marker,variant,screening) VALUES(%s,%s,%s,%s)",
            (swap["id"], marker, variant, ident),
        )
    return _detail(conn, swap["id"])


# --------------------------------------------------------------------------- reads

def _swap(conn, ident, *, lock=False):
    row = conn.execute(
        "SELECT * FROM marker_swaps WHERE id=%s" + (" FOR UPDATE" if lock else ""), (ident,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Placard swap not found")
    return row


def add_read(conn, ident, body, actor):
    swap = _swap(conn, ident, lock=True)
    if swap["state"] != "pending":
        raise DomainError(409, "A signed swap no longer accepts trial reads")
    if not body.masked:
        raise DomainError(409, "Colour-masked trial reads are required")
    previous = conn.execute(
        "SELECT cohort FROM swap_reads WHERE swap=%s AND reader=%s LIMIT 1", (ident, body.reader),
    ).fetchone()
    if previous and previous["cohort"] != body.cohort:
        raise DomainError(409, "A reader's cohort cannot change between light conditions")
    return conn.execute(
        "INSERT INTO swap_reads(swap,reader,cohort,conditions,masked,first_batch,first_symbol,"
        "second_batch,second_symbol,recorded_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (ident, body.reader, body.cohort, body.conditions, body.masked, body.first_batch,
         body.first_symbol, body.second_batch, body.second_symbol, actor),
    ).fetchone()


def _expected(conn, swap):
    first = conn.execute(
        "SELECT p.batch, p.symbol FROM marker_prints p WHERE p.code=%s", (swap["first_marker"],),
    ).fetchone()
    second = conn.execute(
        "SELECT p.batch, p.symbol FROM marker_prints p WHERE p.code=%s", (swap["second_marker"],),
    ).fetchone()
    return first, second


def _covering_trials(conn, swap):
    expected_first, expected_second = _expected(conn, swap)
    rows = conn.execute(
        "SELECT * FROM swap_reads WHERE swap=%s ORDER BY cohort,conditions,reader", (swap["id"],),
    ).fetchall()
    covered, chosen = set(), []
    for row in rows:
        key = (row["cohort"], row["conditions"])
        if key in covered or not row["masked"]:
            continue
        if (row["first_batch"], row["first_symbol"]) != (expected_first["batch"], expected_first["symbol"]):
            continue
        if (row["second_batch"], row["second_symbol"]) != (expected_second["batch"], expected_second["symbol"]):
            continue
        covered.add(key)
        chosen.append(row)
    return covered, chosen


# --------------------------------------------------------------------------- sign

def _receipt(conn, ident, registration=None):
    if registration:
        return conn.execute(
            "SELECT * FROM swap_receipts WHERE swap=%s AND registration=%s", (ident, registration),
        ).fetchone()
    return conn.execute("SELECT * FROM swap_receipts WHERE swap=%s", (ident,)).fetchone()


def _detail(conn, ident):
    swap = _swap(conn, ident)
    receipt = _receipt(conn, ident)
    screens = conn.execute(
        "SELECT ss.marker, ss.variant, s.id AS screening_id, s.result FROM swap_screenings ss "
        "JOIN marker_screenings s ON s.id=ss.screening WHERE ss.swap=%s "
        "ORDER BY ss.marker, ss.variant", (ident,),
    ).fetchall()
    reads = conn.execute(
        "SELECT id, reader, cohort, conditions, masked, first_batch, first_symbol, second_batch, "
        "second_symbol, recorded_by, recorded_at FROM swap_reads WHERE swap=%s "
        "ORDER BY cohort, conditions, reader", (ident,),
    ).fetchall()
    if receipt is not None:
        receipt["trials"] = conn.execute(
            "SELECT r.id, r.reader, r.cohort, r.conditions, r.first_batch, r.first_symbol, "
            "r.second_batch, r.second_symbol FROM swap_receipt_reads rr "
            "JOIN swap_reads r ON r.id=rr.read_id WHERE rr.receipt=%s "
            "ORDER BY r.cohort, r.conditions", (ident,),
        ).fetchall()
    return {"swap": swap, "receipt": receipt, "screenings": screens, "reads": reads}


def sign(conn, ident, body, actor):
    # Lock the swap row first, so a concurrent retry with the same registration
    # queues behind us and then observes the committed receipt below.
    swap = _swap(conn, ident, lock=True)
    # Idempotent retry: a previously committed receipt is returned untouched.
    prior = _receipt(conn, ident, body.registration)
    if prior is not None:
        return _detail(conn, ident)
    clash = conn.execute(
        "SELECT swap FROM swap_receipts WHERE registration=%s", (body.registration,),
    ).fetchone()
    if clash is not None:
        raise DomainError(409, "Registration already signed for a different swap")
    if swap["state"] != "pending":
        raise DomainError(409, "Swap is not pending")

    # Both bays are locked together; a concurrent single-slot mount on either
    # settles first, so we re-read and confirm the two original placards remain.
    bays = _locked_bays(conn, (swap["first_bay"], swap["second_bay"]))
    _adjacent(bays[swap["first_bay"]], bays[swap["second_bay"]])
    first_now = _occupant(conn, swap["first_bay"])
    second_now = _occupant(conn, swap["second_bay"])
    if first_now is None or first_now["marker"] != swap["first_old"]:
        raise DomainError(409, "The original placard on the first bay is no longer in place")
    if second_now is None or second_now["marker"] != swap["second_old"]:
        raise DomainError(409, "The original placard on the second bay is no longer in place")
    if body.removed_first != swap["first_old"] or body.removed_second != swap["second_old"]:
        raise DomainError(409, "The removal codes must name the two placards currently in place")

    markers = _locked_markers(conn, (swap["first_marker"], swap["second_marker"],
                                     swap["first_old"], swap["second_old"]))
    if markers[swap["first_marker"]]["state"] != "draft" or markers[swap["second_marker"]]["state"] != "draft":
        raise DomainError(409, "New placards are no longer drafts")

    screens = conn.execute(
        "SELECT ss.marker, ss.variant, s.result FROM swap_screenings ss "
        "JOIN marker_screenings s ON s.id=ss.screening WHERE ss.swap=%s", (ident,),
    ).fetchall()
    if len(screens) != 4:
        raise DomainError(409, "The swap is missing one of its four screens")
    if any(not row["result"]["eligible"] for row in screens):
        raise DomainError(409, "Every screen must still pass the original threshold")
    if len({(row["marker"], row["variant"]) for row in screens}) != 4:
        raise DomainError(409, "Each new placard needs both screen variants")
    if len({row["result"]["training_sha256"] for row in screens}) != 1:
        raise DomainError(409, "The four screens must share one reference corpus")

    covered, trials = _covering_trials(conn, swap)
    if covered != REQUIRED_TRIALS:
        missing = REQUIRED_TRIALS - covered
        raise DomainError(
            409,
            "No reader reported both bays correctly for: "
            + ", ".join(f"{cohort}/{light}" for cohort, light in sorted(missing)),
        )

    # Apply both bay changes in the one transaction.
    for old in (swap["first_old"], swap["second_old"]):
        conn.execute("UPDATE marker_prints SET state='retired' WHERE code=%s", (old,))
    for new in (swap["first_marker"], swap["second_marker"]):
        conn.execute("UPDATE marker_prints SET state='active' WHERE code=%s", (new,))
    conn.execute(
        "UPDATE bay_mounts SET marker=%s, physical_code=%s WHERE bay=%s",
        (swap["first_marker"], body.first_physical_code, swap["first_bay"]),
    )
    conn.execute(
        "UPDATE bay_mounts SET marker=%s, physical_code=%s WHERE bay=%s",
        (swap["second_marker"], body.second_physical_code, swap["second_bay"]),
    )
    conn.execute("UPDATE marker_swaps SET state='signed', signed_by=%s, signed_at=now() WHERE id=%s",
                 (actor, ident))

    def sid(marker, variant):
        return conn.execute(
            "SELECT screening FROM swap_screenings WHERE swap=%s AND marker=%s AND variant=%s",
            (ident, marker, variant),
        ).fetchone()["screening"]

    conn.execute(
        "INSERT INTO swap_receipts(swap,registration,screening_first_ink,screening_first_no_ink,"
        "screening_second_ink,screening_second_no_ink,signed_by) VALUES(%s,%s,%s,%s,%s,%s,%s)",
        (ident, body.registration, sid(swap["first_marker"], "with_ink"),
         sid(swap["first_marker"], "without_ink"), sid(swap["second_marker"], "with_ink"),
         sid(swap["second_marker"], "without_ink"), actor),
    )
    for row in trials:
        conn.execute(
            "INSERT INTO swap_receipt_reads(receipt,read_id,cohort,conditions) VALUES(%s,%s,%s,%s)",
            (ident, row["id"], row["cohort"], row["conditions"]),
        )
    return _detail(conn, ident)


def get(conn, ident):
    return _detail(conn, ident)
