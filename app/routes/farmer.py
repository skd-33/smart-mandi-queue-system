from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.i18n import tr, tr_err
from app.routes import current_user, login_required
from app.services import ServiceError, booking as bk, payment, queue, status as st

bp = Blueprint("farmer", __name__, url_prefix="/farmer")

BOOKING_SQL = """
SELECT b.*, s.date, s.start, s.end, c.name AS centre_name, c.location,
       p.crop, p.unit, p.declared_qty, p.measured_qty, pay.status AS payment_status
FROM bookings b JOIN slots s ON s.id = b.slot_id JOIN centres c ON c.id = s.centre_id
JOIN procurement_records p ON p.booking_id = b.id JOIN payment_records pay ON pay.booking_id = b.id
WHERE b.farmer_id = ? """


@bp.route("/")
@login_required("farmer")
def home():
    db, u = get_db(), current_user()
    rows = db.execute(BOOKING_SQL + "ORDER BY s.date DESC, s.start DESC", (u["id"],)).fetchall()
    active = [r for r in rows if r["status"] not in st.RELEASED and r["status"] != st.COMPLETED]
    past = [r for r in rows if r not in active]
    positions = {r["id"]: queue.position(db, r["id"]) for r in active}
    notes = db.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 5",
                       (u["id"],)).fetchall()
    return render_template("farmer/home.html", active=active, past=past, positions=positions, notes=notes)


@bp.route("/book", methods=["GET", "POST"])
@login_required("farmer")
def book():
    db, u = get_db(), current_user()
    if request.method == "POST":
        try:
            bid = bk.create_booking(db, u["id"], request.form.get("slot_id", type=int),
                                    request.form.get("crop"), request.form.get("declared_qty"))
            flash(tr("Slot booked. Keep your token number."), "ok")
            return redirect(url_for("farmer.booking", booking_id=bid))
        except ServiceError as e:
            flash(tr_err(e), "error")
    slots = bk.slots_with_availability(db, farmer_id=u["id"], open_only=True)
    dates = bk.open_dates(slots)
    # date-first booking: pick a date the mandi owner has opened, then a slot on that date
    chosen = request.args.get("date") or request.form.get("date")
    if chosen not in [d for d, _left in dates]:
        chosen = next((d for d, left in dates if left > 0), dates[0][0] if dates else None)
    return render_template("farmer/book.html", slots=[s for s in slots if s["date"] == chosen], dates=dates,
                           chosen=chosen, crops=bk.CROPS)


@bp.route("/booking/<int:booking_id>")
@login_required("farmer")
def booking(booking_id):
    db, u = get_db(), current_user()
    b = db.execute(BOOKING_SQL + "AND b.id = ?", (u["id"], booking_id)).fetchone()
    if b is None:
        abort(404)
    return render_template("farmer/booking.html", b=b, pos=queue.position(db, booking_id),
                           history=st.history(db, booking_id), can_cancel=b["status"] in st.FARMER_CAN_CANCEL,
                           payments=payment.STATUSES)


@bp.route("/booking/<int:booking_id>/cancel", methods=["POST"])
@login_required("farmer")
def cancel(booking_id):
    try:
        st.change_status(get_db(), booking_id, st.CANCELLED, current_user())
        flash(tr("Booking cancelled."), "ok")
    except ServiceError as e:
        flash(tr_err(e), "error")
    return redirect(url_for("farmer.booking", booking_id=booking_id))
