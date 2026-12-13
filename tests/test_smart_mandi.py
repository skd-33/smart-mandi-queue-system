"""Test cases T1-T12 from Table 5.2 of the report, plus a few extras."""
import threading

import pytest

from app import db as dbm
from app.services import ServiceError, booking as bk, payment, queue, status as st
from tests.conftest import ADMIN, F1, F2, first_slot, login, post


def make_booking(db, farmer=F1, slot=None):
    return bk.create_booking(db, farmer["id"], slot or first_slot(db), "Wheat", 500)


def to_waiting(db, bid):
    st.change_status(db, bid, st.CONFIRMED, ADMIN)
    st.check_in(db, bid, ADMIN)


# ---- T1, T2 authentication
def test_t1_farmer_cannot_open_admin_routes(client):
    login(client, "9000000002", "demo123")
    assert client.get("/admin/").status_code == 403
    assert client.get("/admin/slots").status_code == 403


def test_t2_wrong_password_rejected(client):
    r = login(client, "9000000002", "wrong")
    assert b"Wrong mobile number or password" in r.data
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_anonymous_redirected_to_login(client):
    assert client.get("/farmer/").headers["Location"].endswith("/login")


def test_post_without_csrf_rejected(client):
    assert client.post("/login", data={"phone": "9000000002", "password": "demo123"}).status_code == 400


# ---- T3-T6 booking
def test_t3_book_available_slot_issues_unique_token(db):
    a, b = make_booking(db, F1), make_booking(db, F2)
    toks = [r["token"] for r in db.execute("SELECT token FROM bookings")]
    assert len(set(toks)) == 2
    assert db.execute("SELECT status FROM bookings WHERE id=?", (a,)).fetchone()[0] == st.SLOT_BOOKED
    assert db.execute("SELECT COUNT(*) FROM status_history WHERE booking_id=?", (a,)).fetchone()[0] == 1


def test_t4_full_slot_rejected(db):
    sid = db.execute("INSERT INTO slots (centre_id,date,start,end,capacity) VALUES (1,'2999-01-01','06:00','07:00',1)").lastrowid
    make_booking(db, F1, sid)
    with pytest.raises(ServiceError, match="full"):
        make_booking(db, F2, sid)


def test_t5_concurrent_booking_of_last_place(app):
    path = app.config["DATABASE"]
    conn = dbm.connect(path)
    sid = conn.execute("INSERT INTO slots (centre_id,date,start,end,capacity) VALUES (1,'2999-01-01','06:00','07:00',1)").lastrowid
    conn.close()
    results = []

    def worker(farmer_id):
        c = dbm.connect(path)
        try:
            bk.create_booking(c, farmer_id, sid, "Wheat", 100)
            results.append("ok")
        except ServiceError:
            results.append("full")
        finally:
            c.close()

    ts = [threading.Thread(target=worker, args=(f,)) for f in (2, 3, 4, 2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert results.count("ok") == 1


def test_t6_same_farmer_same_slot_twice(db):
    make_booking(db)
    with pytest.raises(ServiceError, match="already"):
        make_booking(db)


def test_invalid_quantity_rejected(db):
    with pytest.raises(ServiceError):
        bk.create_booking(db, 2, first_slot(db), "Wheat", -5)
    with pytest.raises(ServiceError):
        bk.create_booking(db, 2, first_slot(db), "", 10)


# ---- T7, T8 queue
def test_t7_second_checkin_rejected(db):
    bid = make_booking(db)
    to_waiting(db, bid)
    with pytest.raises(ServiceError):
        st.check_in(db, bid, ADMIN)


def test_t8_cancelled_booking_leaves_queue_and_positions_update(db):
    ids = [make_booking(db, f) for f in (F1, F2)]
    for i in ids:
        to_waiting(db, i)
    assert [queue.position(db, i) for i in ids] == [1, 2]
    # first one cannot be cancelled once waiting, so cancel via a booking that has not arrived
    third = bk.create_booking(db, 4, first_slot(db), "Maize", 50)
    st.change_status(db, third, st.CANCELLED, {"id": 4, "role": "farmer"})
    assert queue.position(db, third) is None
    # a no-show: missed booking never entered queue; positions unchanged
    assert [queue.position(db, i) for i in ids] == [1, 2]


def test_queue_order_is_check_in_order(db):
    a, b = make_booking(db, F1), make_booking(db, F2)
    st.change_status(db, a, st.CONFIRMED, ADMIN); st.change_status(db, b, st.CONFIRMED, ADMIN)
    st.check_in(db, b, ADMIN)
    st.check_in(db, a, ADMIN)
    assert queue.position(db, b) == 1 and queue.position(db, a) == 2


# ---- T9, T10 procurement
def test_t9_invalid_transition_rejected(db):
    bid = make_booking(db)
    with pytest.raises(ServiceError):
        st.change_status(db, bid, st.COMPLETED, ADMIN)
    assert db.execute("SELECT status FROM bookings WHERE id=?", (bid,)).fetchone()[0] == st.SLOT_BOOKED


def test_t10_measured_quantity_separate_and_history_written(db):
    bid = make_booking(db)
    to_waiting(db, bid)
    st.change_status(db, bid, st.WEIGHING, ADMIN)
    with pytest.raises(ServiceError):
        st.complete(db, bid, ADMIN)           # no measured quantity yet
    st.record_quantity(db, bid, 480, ADMIN)
    st.complete(db, bid, ADMIN)
    r = db.execute("SELECT declared_qty, measured_qty FROM procurement_records WHERE booking_id=?", (bid,)).fetchone()
    assert (r["declared_qty"], r["measured_qty"]) == (500, 480)
    path = [h["new_status"] for h in st.history(db, bid)]
    assert path == [st.SLOT_BOOKED, st.CONFIRMED, st.ARRIVED, st.WAITING, st.WEIGHING, st.COMPLETED]


# ---- T11 payment
def test_t11_farmer_cannot_change_payment_status(db):
    bid = make_booking(db)
    with pytest.raises(ServiceError):
        payment.set_payment_status(db, bid, "Completed", F1)


def test_payment_only_after_completion(db):
    bid = make_booking(db)
    with pytest.raises(ServiceError):
        payment.set_payment_status(db, bid, "Processing", ADMIN)
    to_waiting(db, bid); st.change_status(db, bid, st.WEIGHING, ADMIN)
    st.record_quantity(db, bid, 10, ADMIN); st.complete(db, bid, ADMIN)
    payment.set_payment_status(db, bid, "Processing", ADMIN)
    assert db.execute("SELECT status FROM payment_records WHERE booking_id=?", (bid,)).fetchone()[0] == "Processing"


def test_farmer_cannot_cancel_after_arrival_or_others_booking(db):
    bid = make_booking(db)
    with pytest.raises(ServiceError):
        st.change_status(db, bid, st.CANCELLED, F2)
    to_waiting(db, bid)
    with pytest.raises(ServiceError):
        st.change_status(db, bid, st.CANCELLED, F1)


# ---- T12 persistence
def test_t12_data_persists_after_restart(app):
    path = app.config["DATABASE"]
    c = dbm.connect(path); bid = make_booking(c); c.close()
    from app import create_app
    app2 = create_app({"TESTING": True, "DATABASE": path})
    c2 = dbm.connect(app2.config["DATABASE"])
    assert c2.execute("SELECT COUNT(*) FROM bookings WHERE id=?", (bid,)).fetchone()[0] == 1


# ---- end-to-end through the web UI
def test_web_flow_farmer_books_admin_processes(app):
    f, a = app.test_client(), app.test_client()
    login(f, "9000000002", "demo123")
    r = f.get("/farmer/book"); assert b"Book a slot" in r.data
    conn = dbm.connect(app.config["DATABASE"]); sid = first_slot(conn)
    r = post(f, "/farmer/book", slot_id=sid, crop="Wheat", declared_qty="300", follow_redirects=False)
    assert r.status_code == 302
    bid = conn.execute("SELECT id FROM bookings").fetchone()[0]
    login(a, "9000000001", "admin123")
    for act in ("confirm", "checkin", "weigh"):
        assert post(a, f"/admin/booking/{bid}/action", action=act).status_code == 302
    post(a, f"/admin/booking/{bid}/action", action="quantity", measured_qty="290")
    post(a, f"/admin/booking/{bid}/action", action="complete")
    post(a, f"/admin/booking/{bid}/action", action="payment", payment_status="Completed")
    page = f.get(f"/farmer/booking/{bid}").data
    assert b"Procurement Completed" in page and b"Completed" in page
    assert conn.execute("SELECT status FROM bookings").fetchone()[0] == st.COMPLETED


def test_admin_next_redirect_not_open(app):
    a = app.test_client(); login(a, "9000000001", "admin123")
    r = post(a, "/admin/booking/1/action", action="bogus", next="//evil.com")
    assert "evil.com" not in r.headers.get("Location", "")
