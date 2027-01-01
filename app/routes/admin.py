from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.db import get_db, today
from app.i18n import tr, tr_err
from app.routes import current_user, login_required
from app.services import ServiceError, booking as bk, payment, queue, status as st

bp = Blueprint("admin", __name__, url_prefix="/admin")

DETAIL_SQL = """
SELECT b.*, s.date, s.start, s.end, s.centre_id, u.name AS farmer_name, u.phone,
       p.crop, p.unit, p.declared_qty, p.measured_qty, pay.status AS payment_status
FROM bookings b JOIN slots s ON s.id = b.slot_id JOIN users u ON u.id = b.farmer_id
JOIN procurement_records p ON p.booking_id = b.id JOIN payment_records pay ON pay.booking_id = b.id """


def _centre(db, user):
    c = db.execute("SELECT * FROM centres WHERE admin_id = ?", (user["id"],)).fetchone()
    if c is None:
        abort(403)
    return c


@bp.route("/")
@login_required("admin")
def dashboard():
    db, u = get_db(), current_user()
    centre = _centre(db, u)
    day = request.args.get("date") or today()
    slots = [s for s in bk.slots_with_availability(db, centre["id"], day) if s["date"] == day]
    rows = db.execute(DETAIL_SQL + "WHERE s.centre_id = ? AND s.date = ? ORDER BY s.start, b.id",
                      (centre["id"], day)).fetchall()
    waiting = queue.waiting_queue(db, centre["id"], day)
    return render_template("admin/dashboard.html", centre=centre, day=day, slots=slots, rows=rows,
                           waiting=waiting, serving=queue.now_serving(db, centre["id"], day))


@bp.route("/slots", methods=["GET", "POST"])
@login_required("admin")
def slots():
    db, u = get_db(), current_user()
    centre = _centre(db, u)
    if request.method == "POST":
        try:
            bk.create_slot(db, centre["id"], request.form.get("date"), request.form.get("start"),
                           request.form.get("end"), request.form.get("capacity"))
            flash(tr("Slot created."), "ok")
        except ServiceError as e:
            flash(tr_err(e), "error")
        return redirect(url_for("admin.slots"))
    return render_template("admin/slots.html", centre=centre, today=today(),
                           slots=bk.slots_with_availability(db, centre["id"]),
                           booked=bk.bookings_by_slot(db, centre["id"]))


@bp.route("/booking/<int:booking_id>")
@login_required("admin")
def booking(booking_id):
    db, u = get_db(), current_user()
    centre = _centre(db, u)
    b = db.execute(DETAIL_SQL + "WHERE b.id = ? AND s.centre_id = ?", (booking_id, centre["id"])).fetchone()
    if b is None:
        abort(404)
    return render_template("admin/booking.html", b=b, pos=queue.position(db, booking_id),
                           history=st.history(db, booking_id), nxt=st.TRANSITIONS[b["status"]],
                           payments=payment.STATUSES)


@bp.route("/booking/<int:booking_id>/action", methods=["POST"])
@login_required("admin")
def action(booking_id):
    db, u = get_db(), current_user()
    centre = _centre(db, u)
    if db.execute("SELECT 1 FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE b.id=? AND s.centre_id=?",
                  (booking_id, centre["id"])).fetchone() is None:
        abort(404)
    act = request.form.get("action")
    simple = {"confirm": st.CONFIRMED, "weigh": st.WEIGHING, "resume": st.WEIGHING, "hold": st.ON_HOLD,
              "reject": st.REJECTED, "miss": st.MISSED, "cancel": st.CANCELLED}
    try:
        if act == "checkin":
            st.check_in(db, booking_id, u)
        elif act in simple:
            st.change_status(db, booking_id, simple[act], u)
        elif act == "quantity":
            st.record_quantity(db, booking_id, request.form.get("measured_qty"), u)
        elif act == "complete":
            st.complete(db, booking_id, u)
        elif act == "payment":
            payment.set_payment_status(db, booking_id, request.form.get("payment_status"), u)
        else:
            raise ServiceError("Unknown action.")
        flash(tr("Updated."), "ok")
    except ServiceError as e:
        flash(tr_err(e), "error")
    nxt = request.form.get("next", "")
    if not (nxt.startswith("/admin") and not nxt.startswith("//")):
        nxt = url_for("admin.booking", booking_id=booking_id)
    return redirect(nxt)
