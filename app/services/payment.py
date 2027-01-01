"""Payment *status* only. The system never moves money."""
from app.db import now, transaction
from app.i18n import note_code
from app.services import ServiceError
from app.services.status import COMPLETED

STATUSES = ("Pending", "Processing", "Completed")


def set_payment_status(db, booking_id, status, actor):
    if actor["role"] != "admin":
        raise ServiceError("Only the centre administrator can update payment status.")
    if status not in STATUSES:
        raise ServiceError("Invalid payment status.")
    with transaction(db):
        b = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if b is None:
            raise ServiceError("Booking not found.")
        if status != "Pending" and b["status"] != COMPLETED:
            raise ServiceError("Payment can move past 'Pending' only after procurement is completed.")
        db.execute("UPDATE payment_records SET status = ?, updated_by = ?, updated_at = ?"
                   " WHERE booking_id = ?", (status, actor["id"], now(), booking_id))
        db.execute("INSERT INTO notifications (user_id, message, created_at) VALUES (?, ?, ?)",
                   (b["farmer_id"], note_code("payment", b["token"], status), now()))
