"""Slot booking. Capacity is checked inside a BEGIN IMMEDIATE transaction."""
import sqlite3
from datetime import date

from app.db import now, transaction
from app.services import ServiceError
from app.services.status import RELEASED, SLOT_BOOKED

CROPS = ["Wheat", "Paddy (rice)", "Maize", "Ragi", "Jowar", "Tur (pigeon pea)", "Groundnut", "Other"]


def slots_with_availability(db, centre_id=None, from_date=None, farmer_id=None):
    from_date = from_date or date.today().isoformat()
    q = f"""
    SELECT s.*, c.name AS centre_name,
      (SELECT COUNT(*) FROM bookings b WHERE b.slot_id = s.id
         AND b.status NOT IN ({",".join("?" * len(RELEASED))})) AS taken,
      (SELECT COUNT(*) FROM bookings b WHERE b.slot_id = s.id AND b.farmer_id = ?) AS mine
    FROM slots s JOIN centres c ON c.id = s.centre_id
    WHERE s.date >= ? {"AND s.centre_id = ?" if centre_id else ""}
    ORDER BY s.date, s.start"""
    args = [*RELEASED, farmer_id or 0, from_date] + ([centre_id] if centre_id else [])
    return db.execute(q, args).fetchall()


def create_slot(db, centre_id, day, start, end, capacity):
    try:
        capacity = int(capacity)
    except (TypeError, ValueError):
        raise ServiceError("Capacity must be a whole number.")
    if capacity < 1 or capacity > 500:
        raise ServiceError("Capacity must be between 1 and 500.")
    if not (day and start and end) or start >= end:
        raise ServiceError("Enter a date and a start time earlier than the end time.")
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
    try:
        qty = float(declared_qty)
    except (TypeError, ValueError):
        raise ServiceError("Enter the approximate quantity as a number.")
    if qty <= 0:
        raise ServiceError("Quantity must be greater than zero.")
    try:
        with transaction(db):
            slot = db.execute("SELECT * FROM slots WHERE id = ?", (slot_id,)).fetchone()
            if slot is None:
                raise ServiceError("Slot not found.")
            if slot["date"] < date.today().isoformat():
                raise ServiceError("This slot is in the past.")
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
                       (farmer_id, f"Slot booked. Your token is {token}.", now()))
    except sqlite3.IntegrityError:
        raise ServiceError("You already have a booking for this slot.")
    return bid
