"""Slot booking. Capacity is checked inside a BEGIN IMMEDIATE transaction."""
import sqlite3
from datetime import datetime, timedelta

from app.db import now, now_dt, today, transaction
from app.i18n import note_code
from app.services import ServiceError, parse_qty
from app.services.status import RELEASED, SLOT_BOOKED

CROPS = ["Wheat", "Paddy (rice)", "Maize", "Ragi", "Jowar", "Tur (pigeon pea)", "Groundnut", "Other"]


def slots_with_availability(db, centre_id=None, from_date=None, farmer_id=None, open_only=False):
    from_date = from_date or today()
    q = f"""
    SELECT s.*, c.name AS centre_name,
      (SELECT COUNT(*) FROM bookings b WHERE b.slot_id = s.id
         AND b.status NOT IN ({",".join("?" * len(RELEASED))})) AS taken,
      (SELECT COUNT(*) FROM bookings b WHERE b.slot_id = s.id AND b.farmer_id = ?) AS mine
    FROM slots s JOIN centres c ON c.id = s.centre_id
    WHERE s.date >= ? {"AND s.centre_id = ?" if centre_id else ""}
    {"AND (s.date > ? OR s.end > ?)" if open_only else ""}
    ORDER BY s.date, s.start"""
    args = [*RELEASED, farmer_id or 0, from_date] + ([centre_id] if centre_id else [])
    if open_only:  # hide slots that already ended today
        args += [today(), now_dt().strftime("%H:%M")]
    return db.execute(q, args).fetchall()


def open_dates(slots):
    """[(date, places_left)] for dates that still have a slot that has not ended (mandi owner decides these)."""
    out = {}
    for s in slots:
        out[s["date"]] = out.get(s["date"], 0) + (0 if s["mine"] else max(s["capacity"] - s["taken"], 0))
    return sorted(out.items())


def bookings_by_slot(db, centre_id, from_date=None):
    """{slot_id: [booking rows with farmer name/phone/crop]} for the mandi owner's slot list."""
    rows = db.execute(
        "SELECT b.slot_id, b.token, b.status, u.name AS farmer_name, u.phone, p.crop, p.declared_qty, p.unit"
        " FROM bookings b JOIN slots s ON s.id = b.slot_id JOIN users u ON u.id = b.farmer_id"
        " JOIN procurement_records p ON p.booking_id = b.id"
        " WHERE s.centre_id = ? AND s.date >= ? ORDER BY b.id", (centre_id, from_date or today())).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r["slot_id"], []).append(r)
    return out


def create_slot(db, centre_id, day, start, end, capacity):
    try:
        capacity = int(capacity)
    except (TypeError, ValueError):
        raise ServiceError("Capacity must be a whole number.")
    if capacity < 1 or capacity > 500:
        raise ServiceError("Capacity must be between 1 and 500.")
    try:
        d = datetime.strptime(day or "", "%Y-%m-%d").date()
        t0, t1 = (datetime.strptime(x or "", "%H:%M") for x in (start, end))
    except ValueError:
        raise ServiceError("Enter a valid date and start/end times.")
    if t0 >= t1:
        raise ServiceError("Enter a date and a start time earlier than the end time.")
    if d < now_dt().date():
        raise ServiceError("The slot date cannot be in the past.")
    if d > now_dt().date() + timedelta(days=90):
        raise ServiceError("Slots can be created up to 90 days ahead.")
    if d == now_dt().date() and t1.strftime("%H:%M") <= now_dt().strftime("%H:%M"):
        raise ServiceError("That time has already passed today.")
    day, start, end = d.isoformat(), t0.strftime("%H:%M"), t1.strftime("%H:%M")
    try:
        with transaction(db):
            db.execute("INSERT INTO slots (centre_id, date, start, end, capacity) VALUES (?,?,?,?,?)",
                       (centre_id, day, start, end, capacity))
    except sqlite3.IntegrityError:
        raise ServiceError("A slot already starts at that time on that date.")


def create_booking(db, farmer_id, slot_id, crop, declared_qty, unit="kg"):
    crop = (crop or "").strip()
    if not crop:
        raise ServiceError("Select a crop.")
    if crop not in CROPS:
        raise ServiceError("Select a crop from the list.")
    qty = parse_qty(declared_qty, "Approximate quantity")
    try:
        with transaction(db):
            slot = db.execute("SELECT * FROM slots WHERE id = ?", (slot_id,)).fetchone()
            if slot is None:
                raise ServiceError("Slot not found.")
            if slot["date"] < today() or (slot["date"] == today() and slot["end"] <= now_dt().strftime("%H:%M")):
                raise ServiceError("This slot has already ended.")
            if db.execute("SELECT 1 FROM bookings WHERE farmer_id = ? AND slot_id = ?", (farmer_id, slot_id)).fetchone():
                raise ServiceError("You already have a booking for this slot.")
            taken = db.execute(
                f"SELECT COUNT(*) FROM bookings WHERE slot_id = ? AND status NOT IN "
                f"({','.join('?' * len(RELEASED))})", (slot_id, *RELEASED)).fetchone()[0]
            if taken >= slot["capacity"]:
                raise ServiceError("This slot is full. Please choose another slot.")
            seq = db.execute(
                "SELECT COUNT(*) FROM bookings b JOIN slots s ON s.id = b.slot_id"
                " WHERE s.centre_id = ? AND s.date = ?", (slot["centre_id"], slot["date"])).fetchone()[0] + 1
            token = "SM%d-%s-%03d" % (slot["centre_id"], slot["date"][5:].replace("-", ""), seq)
            cur = db.execute(
                "INSERT INTO bookings (farmer_id, slot_id, token, status, created_at) VALUES (?,?,?,?,?)",
                (farmer_id, slot_id, token, SLOT_BOOKED, now()))
            bid = cur.lastrowid
            db.execute("INSERT INTO procurement_records (booking_id, crop, unit, declared_qty)"
                       " VALUES (?,?,?,?)", (bid, crop, unit, qty))
            db.execute("INSERT INTO payment_records (booking_id, status, updated_at)"
                       " VALUES (?, 'Pending', ?)", (bid, now()))
            db.execute("INSERT INTO status_history (booking_id, old_status, new_status, changed_by, changed_at)"
                       " VALUES (?, NULL, ?, ?, ?)", (bid, SLOT_BOOKED, farmer_id, now()))
            db.execute("INSERT INTO notifications (user_id, message, created_at) VALUES (?,?,?)",
                       (farmer_id, note_code("booked", token), now()))
    except sqlite3.IntegrityError:  # lost a race on UNIQUE(farmer_id, slot_id)
        raise ServiceError("You already have a booking for this slot, or it was just taken. Please try again.")
    return bid
