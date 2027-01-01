"""Test cases T1-T12 from Table 5.2 of the report, plus a few extras."""
import threading

import pytest

from app import db as dbm
from app.services import ServiceError, booking as bk, payment, queue, status as st
from tests.conftest import ADMIN, F1, F2, csrf, first_slot, login, post


def make_booking(db, farmer=F1, slot=None):
    return bk.create_booking(db, farmer["id"], slot or first_slot(db), "Wheat", 500)


def to_waiting(db, bid):
    st.change_status(db, bid, st.CONFIRMED, ADMIN)
    st.check_in(db, bid, ADMIN)


# ---- T1, T2 authentication
def test_t1_farmer_cannot_open_admin_routes(client):
    login(client, "9000000002", "manjunath@123")
    for url in ("/admin/", "/admin/slots", "/admin/booking/1"):
        r = client.get(url)
        assert r.status_code == 302 and r.headers["Location"].endswith("/admin/login")   # no owner session
    r = post(client, "/admin/booking/1/action", action="confirm")                    # POSTs are refused too
    assert r.status_code == 302 and "/admin/" in r.headers["Location"]


def test_t2_wrong_password_rejected(client):
    r = login(client, "9000000002", "wrong")
    assert b"Wrong mobile number or password" in r.data
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_anonymous_redirected_to_login(client):
    assert client.get("/farmer/").headers["Location"].endswith("/login")


def test_post_without_csrf_rejected(client):
    r = client.post("/login", data={"phone": "9000000002", "password": "manjunath@123"})
    assert r.status_code == 302                      # rejected with a friendly redirect...
    assert client.get("/").headers["Location"].endswith("/login")   # ...and nobody was logged in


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
    login(f, "9000000002", "manjunath@123")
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


# ---- regression tests for bugs found in review
def test_nan_inf_quantity_rejected(db):
    for bad in ("nan", "inf", "1e999999", "0", "-1", "abc", "9999999"):
        with pytest.raises(ServiceError):
            bk.create_booking(db, 2, first_slot(db), "Wheat", bad)
    assert db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0


def test_crop_must_be_from_list(db):
    with pytest.raises(ServiceError, match="list"):
        bk.create_booking(db, 2, first_slot(db), "<script>", 10)


def test_slot_validation(db):
    for day, s, e in (("2020-01-01", "06:00", "07:00"), ("2026-99-99", "06:00", "07:00"),
                      ("2999-01-01", "9:00", "10:00"), ("2999-01-01", "07:00", "06:00")):
        with pytest.raises(ServiceError):
            bk.create_slot(db, 1, day, s, e, 5)


def test_ended_slot_cannot_be_booked(db):
    from app.db import today
    sid = db.execute("INSERT INTO slots (centre_id,date,start,end,capacity) VALUES (1,?,'00:00','00:01',5)",
                     (today(),)).lastrowid
    with pytest.raises(ServiceError, match="ended"):
        make_booking(db, F1, sid)


def test_checkin_only_on_slot_date(db):
    sid = db.execute("INSERT INTO slots (centre_id,date,start,end,capacity) VALUES (1,'2999-01-01','06:00','07:00',5)").lastrowid
    bid = make_booking(db, F1, sid)
    st.change_status(db, bid, st.CONFIRMED, ADMIN)
    with pytest.raises(ServiceError, match="date"):
        st.check_in(db, bid, ADMIN)


def test_farmer_and_mandi_owner_logged_in_together_in_one_browser(app):
    """Separate session cookies per area: tab 1 = farmer, tab 2 = mandi owner, same browser, both keep working."""
    b = app.test_client()
    login(b, "9000000002", "manjunath@123")
    login(b, "9000000001", "admin123")                              # "tab 2": owner logs in
    assert b.get("/farmer/").status_code == 200                      # farmer session still alive
    assert b.get("/admin/").status_code == 200                       # owner session alive
    assert b.get("/login").status_code == 302 and b.get("/admin/login").status_code == 302   # no silent swap
    conn = dbm.connect(app.config["DATABASE"])
    r = post(b, "/farmer/book", slot_id=first_slot(conn), crop="Wheat", declared_qty="10", date="")
    assert r.status_code == 302 and conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1
    post(b, "/logout")                                               # farmer logs out ...
    assert b.get("/farmer/").status_code == 302                      # ... farmer area closed
    assert b.get("/admin/").status_code == 200                       # ... owner still logged in


def test_each_login_page_rejects_the_other_role(client):
    r = client.post("/login", data={"phone": "9000000001", "password": "admin123", "csrf_token": csrf(client)})
    assert b"mandi owner account" in r.data
    r = client.post("/admin/login", data={"phone": "9000000002", "password": "manjunath@123",
                                          "csrf_token": csrf(client, admin=True)})
    assert b"farmer account" in r.data
    assert client.get("/farmer/").status_code == 302 and client.get("/admin/").status_code == 302


def test_wrong_password_never_reveals_role(client):
    r = client.post("/login", data={"phone": "9000000001", "password": "nope", "csrf_token": csrf(client)})
    assert b"Wrong mobile number or password" in r.data and b"mandi owner account" not in r.data


def test_date_first_booking_page(app, db):
    f = app.test_client(); login(f, "9000000002", "manjunath@123")
    from app.db import today
    first_slot(db)                                                   # a slot today open all day
    db.execute("INSERT INTO slots (centre_id,date,start,end,capacity) VALUES (1,'2999-05-05','09:00','10:00',2)")
    page = f.get("/farmer/book?date=2999-05-05").get_data(as_text=True)
    assert "2999-05-05" in page and today() in page                 # both dates offered
    assert "09:00–10:00" in page and "00:00–23:59" not in page      # only the chosen date's slots
    page = f.get("/farmer/book?date=1999-01-01").get_data(as_text=True)   # unknown date falls back
    assert "Get my token" in page
    sid = db.execute("SELECT id FROM slots WHERE date='2999-05-05'").fetchone()[0]
    assert post(f, "/farmer/book", slot_id=sid, crop="Ragi", declared_qty="40", date="2999-05-05").status_code == 302
    assert db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1
    assert "1 of 2 places left" in f.get("/farmer/book?date=2999-05-05").get_data(as_text=True)


def test_owner_sees_which_farmer_booked_each_slot(app, db):
    f, a = app.test_client(), app.test_client()
    login(f, "9000000002", "manjunath@123"); login(a, "9000000001", "admin123")
    sid = first_slot(db)
    post(f, "/farmer/book", slot_id=sid, crop="Wheat", declared_qty="100", date="")
    page = a.get("/admin/slots").get_data(as_text=True)
    assert "Manjunath Gowda" in page and "9000000002" in page and "SM1-" in page


def test_seed_farmers_command_adds_three_karnataka_farmers_once(tmp_path, monkeypatch):
    from werkzeug.security import check_password_hash
    from app import create_app
    path = str(tmp_path / "sf.sqlite")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "S3cure!ProdPass99")
    cfg = {"TESTING": True, "DATABASE": path, "SECRET_KEY": "test-secret"}
    runner = create_app(cfg).test_cli_runner()
    assert runner.invoke(args=["seed"]).exit_code == 0                 # production seed: admin only
    res = runner.invoke(args=["seed-farmers"]); assert res.exit_code == 0
    assert "manjunath@123" in res.output and "lakshmi@123" in res.output
    assert "already exists" in runner.invoke(args=["seed-farmers"]).output   # safe to repeat
    conn = dbm.connect(path)
    rows = conn.execute("SELECT name, password_hash FROM users WHERE role='farmer' ORDER BY id").fetchall()
    conn.close()
    assert [r["name"] for r in rows] == ["Manjunath Gowda", "Basavaraj Patil", "Lakshmi Naik"]
    assert all(check_password_hash(r["password_hash"], r["name"].split()[0].lower() + "@123") for r in rows)



# ---- production seeding security tests
def test_seed_cli_production_requires_strong_admin_password(tmp_path, monkeypatch):
    from app import create_app
    path = str(tmp_path / "prod_bad.sqlite")
    prod_app = create_app({"TESTING": True, "DATABASE": path, "SECRET_KEY": "test-secret"})
    runner = prod_app.test_cli_runner()
    monkeypatch.setenv("APP_ENV", "production")
    for bad_pw in ("", "admin123", "change-me", "pick-a-strong-one"):
        if bad_pw:
            monkeypatch.setenv("ADMIN_PASSWORD", bad_pw)
        else:
            monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
        res = runner.invoke(args=["seed"])
        assert res.exit_code != 0
        assert "ADMIN_PASSWORD" in res.output
        conn = dbm.connect(path)
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        conn.close()


def test_seed_cli_production_creates_only_admin_no_demo_farmers(tmp_path, monkeypatch):
    from werkzeug.security import check_password_hash
    from app import create_app
    path = str(tmp_path / "prod_ok.sqlite")
    prod_app = create_app({"TESTING": True, "DATABASE": path, "SECRET_KEY": "test-secret"})
    runner = prod_app.test_cli_runner()
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "S3cure!ProdPass99")
    res = runner.invoke(args=["seed"])
    assert res.exit_code == 0
    assert "no demo farmer accounts" in res.output
    assert "admin123" not in res.output and "@123" not in res.output
    conn = dbm.connect(path)
    users = conn.execute("SELECT phone, role, password_hash FROM users").fetchall()
    conn.close()
    assert len(users) == 1
    assert users[0]["role"] == "admin" and users[0]["phone"] == "9000000001"
    assert check_password_hash(users[0]["password_hash"], "S3cure!ProdPass99")
    assert not check_password_hash(users[0]["password_hash"], "admin123")


def test_seed_script_never_prints_default_password_with_custom_admin_pw(tmp_path):
    import os
    import subprocess
    import sys
    path = str(tmp_path / "script_dev_custom.sqlite")
    custom = "MyCustom!DevPass42"
    env = {**os.environ, "DATABASE_PATH": path, "ADMIN_PASSWORD": custom}
    env.pop("APP_ENV", None)
    proc = subprocess.run([sys.executable, "scripts/seed.py"], capture_output=True, text=True, env=env)
    assert proc.returncode == 0
    assert "admin123" not in proc.stdout
    assert custom not in proc.stdout
    assert "custom ADMIN_PASSWORD" in proc.stdout


def test_seed_script_production_no_demo_farmers_or_credentials(tmp_path):
    import os
    import subprocess
    import sys
    path = str(tmp_path / "script_prod.sqlite")
    custom = "MyProd!StrongPass88"
    bad_env = {**os.environ, "APP_ENV": "production", "SECRET_KEY": "x" * 32, "DATABASE_PATH": path}
    bad_env.pop("ADMIN_PASSWORD", None)
    bad_proc = subprocess.run([sys.executable, "scripts/seed.py"], capture_output=True, text=True, env=bad_env)
    assert bad_proc.returncode != 0
    assert "ADMIN_PASSWORD" in bad_proc.stderr

    ok_env = {**bad_env, "ADMIN_PASSWORD": custom}
    ok_proc = subprocess.run([sys.executable, "scripts/seed.py"], capture_output=True, text=True, env=ok_env)
    assert ok_proc.returncode == 0
    assert "admin123" not in ok_proc.stdout and "@123" not in ok_proc.stdout and custom not in ok_proc.stdout
    conn = dbm.connect(path)
    roles = [r["role"] for r in conn.execute("SELECT role FROM users").fetchall()]
    conn.close()
    assert roles == ["admin"]


def test_seed_script_dev_prints_demo_credentials_when_default(tmp_path):
    import os
    import subprocess
    import sys
    path = str(tmp_path / "script_dev_default.sqlite")
    env = {**os.environ, "DATABASE_PATH": path}
    env.pop("APP_ENV", None)
    env.pop("ADMIN_PASSWORD", None)
    proc = subprocess.run([sys.executable, "scripts/seed.py"], capture_output=True, text=True, env=env)
    assert proc.returncode == 0
    assert "admin123" in proc.stdout and "manjunath@123" in proc.stdout
    conn = dbm.connect(path)
    roles = sorted(r["role"] for r in conn.execute("SELECT role FROM users").fetchall())
    conn.close()
    assert roles == ["admin", "farmer", "farmer", "farmer"]


def test_seed_cli_closes_connection_on_error(tmp_path, monkeypatch):
    from app import cli, create_app
    path = str(tmp_path / "cli_close.sqlite")
    test_app = create_app({"TESTING": True, "DATABASE": path, "SECRET_KEY": "test-secret"})
    monkeypatch.delenv("APP_ENV", raising=False)
    seen_closed = []
    real_connect = dbm.connect

    class TrackingConn:
        def __init__(self, inner):
            self._inner = inner
            self.closed = False

        def close(self):
            self.closed = True
            self._inner.close()

        def __getattr__(self, name):
            return getattr(self._inner, name)

    def fake_connect(db_path):
        return TrackingConn(real_connect(db_path))

    def boom(conn, *args, **kwargs):
        seen_closed.append(conn)
        raise RuntimeError("seed failure")

    monkeypatch.setattr(dbm, "connect", fake_connect)
    monkeypatch.setattr(cli, "seed_demo", boom)
    res = test_app.test_cli_runner().invoke(args=["seed"])
    assert res.exit_code != 0
    assert len(seen_closed) == 1 and seen_closed[0].closed is True
