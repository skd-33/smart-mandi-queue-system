"""Status state machine (Table 4.2 of the report). The only code allowed to
change a booking's status; every change writes a status_history row."""
from app.db import now, today, transaction
from app.i18n import note_code
from app.services import ServiceError, parse_qty

SLOT_BOOKED, CONFIRMED, ARRIVED, WAITING = "SLOT_BOOKED", "CONFIRMED", "ARRIVED", "WAITING"
WEIGHING, COMPLETED, ON_HOLD = "WEIGHING", "COMPLETED", "ON_HOLD"
CANCELLED, MISSED, REJECTED = "CANCELLED", "MISSED", "REJECTED"

TRANSITIONS = {
    SLOT_BOOKED: {CONFIRMED, CANCELLED},
    CONFIRMED: {ARRIVED, CANCELLED, MISSED},
    ARRIVED: {WAITING},
    WAITING: {WEIGHING, ON_HOLD},
    WEIGHING: {COMPLETED, ON_HOLD, REJECTED},
    ON_HOLD: {WEIGHING},
    COMPLETED: set(), CANCELLED: set(), MISSED: set(), REJECTED: set(),
}
# statuses that no longer use a place in the slot
RELEASED = (CANCELLED, MISSED, REJECTED)
FARMER_CAN_CANCEL = (SLOT_BOOKED, CONFIRMED)

LABELS = {
    SLOT_BOOKED: "Slot Booked", CONFIRMED: "Confirmed", ARRIVED: "Farmer Arrived",
    WAITING: "Waiting in Queue", WEIGHING: "Weighing / Inspection",
    COMPLETED: "Procurement Completed", ON_HOLD: "On Hold",
    CANCELLED: "Cancelled", MISSED: "Missed Appointment", REJECTED: "Rejected",
}
TIMELINE = [SLOT_BOOKED, CONFIRMED, ARRIVED, WAITING, WEIGHING, COMPLETED]


def _booking(db, booking_id):
    b = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if b is None:
        raise ServiceError("Booking not found.")
    return b


def _apply(db, booking, new, actor_id, extra_sql=""):
    """Validate + apply one transition. Caller owns the transaction."""
    old = booking["status"]
    if new not in TRANSITIONS.get(old, set()):
        raise ServiceError("Cannot change status from '{old}' to '{new}'.", old=LABELS[old], new=LABELS[new])
    db.execute(f"UPDATE bookings SET status = ?{extra_sql} WHERE id = ?", (new, booking["id"]))
    db.execute(
        "INSERT INTO status_history (booking_id, old_status, new_status, changed_by, changed_at)"
        " VALUES (?, ?, ?, ?, ?)", (booking["id"], old, new, actor_id, now()))
    db.execute("INSERT INTO notifications (user_id, message, created_at) VALUES (?, ?, ?)",
               (booking["farmer_id"], note_code("status", booking["token"], new), now()))


def change_status(db, booking_id, new, actor):
    """actor: dict-like with id and role."""
    with transaction(db):
        b = _booking(db, booking_id)
        if actor["role"] == "farmer":
            if b["farmer_id"] != actor["id"]:
                raise ServiceError("This is not your booking.")
            if new != CANCELLED or b["status"] not in FARMER_CAN_CANCEL:
                raise ServiceError("You can only cancel a booking before you arrive.")
        elif actor["role"] != "admin":
            raise ServiceError("Not allowed.")
        _apply(db, b, new, actor["id"])


def check_in(db, booking_id, actor):
    """Confirmed -> Farmer Arrived -> Waiting in Queue (two history rows)."""
    if actor["role"] != "admin":
        raise ServiceError("Only the centre administrator can check farmers in.")
    with transaction(db):
        b = _booking(db, booking_id)
        slot_day = db.execute("SELECT date FROM slots WHERE id = ?", (b["slot_id"],)).fetchone()["date"]
        if slot_day != today():
            raise ServiceError("Check-in is possible only on the slot's date.")
        _apply(db, b, ARRIVED, actor["id"], ", checked_in_at = '%s'" % now())
        b = _booking(db, booking_id)
        _apply(db, b, WAITING, actor["id"])


def record_quantity(db, booking_id, measured_qty, actor):
    if actor["role"] != "admin":
        raise ServiceError("Only the centre administrator can record quantities.")
    qty = parse_qty(measured_qty, "Measured quantity")
    with transaction(db):
        b = _booking(db, booking_id)
        if b["status"] != WEIGHING:
            raise ServiceError("Quantity can be recorded only while weighing.")
        db.execute("UPDATE procurement_records SET measured_qty = ? WHERE booking_id = ?",
                   (qty, booking_id))


def complete(db, booking_id, actor):
    if actor["role"] != "admin":
        raise ServiceError("Only the centre administrator can complete procurement.")
    with transaction(db):
        b = _booking(db, booking_id)
        rec = db.execute("SELECT measured_qty FROM procurement_records WHERE booking_id = ?",
                         (booking_id,)).fetchone()
        if rec["measured_qty"] is None:
            raise ServiceError("Record the measured quantity before completing.")
        _apply(db, b, COMPLETED, actor["id"])


def history(db, booking_id):
    return db.execute(
        "SELECT h.*, u.name AS actor FROM status_history h JOIN users u ON u.id = h.changed_by"
        " WHERE booking_id = ? ORDER BY h.id", (booking_id,)).fetchall()
