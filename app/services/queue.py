"""Queue rules: per centre and date, ordered by check-in time (first come, first served)."""
from app.services.status import WAITING, WEIGHING, ON_HOLD

QUEUE_SQL = """
SELECT b.*, u.name AS farmer_name, s.start, s.end, p.crop, p.declared_qty, p.unit
FROM bookings b
JOIN slots s ON s.id = b.slot_id
JOIN users u ON u.id = b.farmer_id
JOIN procurement_records p ON p.booking_id = b.id
WHERE s.centre_id = ? AND s.date = ? AND b.status = ?
ORDER BY b.checked_in_at, b.id
"""


def waiting_queue(db, centre_id, date):
    return db.execute(QUEUE_SQL, (centre_id, date, WAITING)).fetchall()


def position(db, booking_id):
    """1-based position among WAITING bookings of the same centre/date, else None."""
    b = db.execute("SELECT b.*, s.centre_id, s.date FROM bookings b JOIN slots s ON s.id=b.slot_id"
                   " WHERE b.id = ?", (booking_id,)).fetchone()
    if b is None or b["status"] != WAITING:
        return None
    ahead = db.execute(
        "SELECT COUNT(*) FROM bookings b2 JOIN slots s2 ON s2.id = b2.slot_id"
        " WHERE s2.centre_id = ? AND s2.date = ? AND b2.status = ?"
        " AND (b2.checked_in_at < ? OR (b2.checked_in_at = ? AND b2.id < ?))",
        (b["centre_id"], b["date"], WAITING, b["checked_in_at"], b["checked_in_at"], b["id"])
    ).fetchone()[0]
    return ahead + 1


def now_serving(db, centre_id, date):
    return db.execute(
        "SELECT b.token FROM bookings b JOIN slots s ON s.id=b.slot_id"
        " WHERE s.centre_id=? AND s.date=? AND b.status IN (?, ?) ORDER BY b.id",
        (centre_id, date, WEIGHING, ON_HOLD)).fetchall()
