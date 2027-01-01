"""Kannada support: every text the app can show has a translation, and pages render in both languages."""
import ast
import glob
import os
import re

from app import i18n
from app.services import ServiceError, booking as bk, payment, status as st
from tests.conftest import first_slot, login, post

ROOT = os.path.dirname(os.path.dirname(__file__))
KN_HEADERS = {"Cookie": "lang=kn"}


def _used_texts():
    """English texts the app passes to ServiceError / tr / _ / flash, plus those in templates."""
    found = set()
    for path in glob.glob(os.path.join(ROOT, "app", "**", "*.py"), recursive=True):
        if path.endswith("i18n.py"):
            continue
        for node in ast.walk(ast.parse(open(path, encoding="utf8").read())):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                if name in ("ServiceError", "tr", "flash") and node.args and isinstance(node.args[0], ast.Constant) \
                        and isinstance(node.args[0].value, str):
                    found.add(node.args[0].value)
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "err" for t in node.targets) \
                    and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                found.add(node.value.value)
    for path in glob.glob(os.path.join(ROOT, "app", "templates", "**", "*.html"), recursive=True):
        for m in re.finditer(r'\b_\(\s*(?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\')', open(path, encoding="utf8").read()):
            found.add(m.group(1) or m.group(2))
    return found


def test_every_used_text_has_kannada():
    missing = sorted(t for t in _used_texts() if t not in i18n.KN)
    assert not missing, f"no Kannada for: {missing}"


def test_all_status_labels_crops_payments_have_kannada():
    for t in (*st.LABELS.values(), *payment.STATUSES, *bk.CROPS, "kg"):
        assert t in i18n.KN, t


def test_placeholders_match_between_english_and_kannada():
    for en, kn in i18n.KN.items():
        assert set(re.findall(r"{(\w+)}", en)) == set(re.findall(r"{(\w+)}", kn)), en


def test_kannada_text_is_really_kannada():
    for en, kn in i18n.KN.items():
        assert re.search(r"[\u0C80-\u0CFF]", kn), en


def test_default_is_english_and_cookie_or_browser_switches(client):
    assert b"Log in" in client.get("/login").data
    r = client.get("/login", headers={"Accept-Language": "kn-IN,kn;q=0.9,en;q=0.8"})
    assert "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ".encode() in r.data and b'lang="kn"' in r.data
    client.set_cookie("lang", "kn")
    assert "ಲಾಗಿನ್ ಮಾಡಿ".encode() in client.get("/login").data
    # an explicit cookie beats the browser language
    client.set_cookie("lang", "en")
    assert b"Mobile number" in client.get("/login", headers={"Accept-Language": "kn"}).data


def test_language_switch_sets_cookie_and_blocks_open_redirect(client):
    r = client.get("/lang/kn?next=/register")
    assert r.headers["Location"].endswith("/register") and "lang=kn" in r.headers["Set-Cookie"]
    for bad in ("//evil.com", "https://evil.com", "/\\evil.com"):
        assert client.get(f"/lang/kn?next={bad}").headers["Location"].endswith("/")
    assert "lang=" not in client.get("/lang/xx").headers.get("Set-Cookie", "")


def test_flash_messages_translated(client):
    from tests.conftest import csrf
    client.set_cookie("lang", "kn")
    r = client.post("/login", data={"phone": "9000000002", "password": "wrong", "csrf_token": csrf(client)})
    assert "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಅಥವಾ ಪಾಸ್".encode() in r.data and b"Wrong mobile" not in r.data


def test_service_error_with_params_translated(app, client):
    e = ServiceError("Cannot change status from '{old}' to '{new}'.", old="Completed", new="Confirmed")
    assert str(e) == "Cannot change status from 'Completed' to 'Confirmed'."          # English for logs/tests
    with app.test_request_context(headers=KN_HEADERS):
        out = i18n.tr_err(e)
    assert "ಸ್ಥಿತಿಯಿಂದ" in out and "Completed" not in out


def test_404_and_403_pages_translated(client):
    assert b"Page not found" in client.get("/nope").data
    client.set_cookie("lang", "kn")
    assert "ಪುಟ ಸಿಗಲಿಲ್ಲ".encode() in client.get("/nope").data
    login(client, "9000000002", "manjunath@123")
    with client.session_transaction() as s:           # force a farmer-area session that holds the owner id
        s["user_id"] = 1
    r = client.get("/farmer/")
    assert r.status_code == 403 and "ಅನುಮತಿ ಇಲ್ಲ".encode() in r.data


def test_all_pages_render_in_kannada(app, db):
    """Farmer and admin walk through every page in Kannada; no template errors, Kannada visible, no raw English UI."""
    f, a = app.test_client(), app.test_client()
    for c in (f, a):
        c.set_cookie("lang", "kn")
    login(f, "9000000002", "manjunath@123"); login(a, "9000000001", "admin123")
    sid = first_slot(db)
    r = post(f, "/farmer/book", slot_id=sid, crop="Wheat", declared_qty="300")
    assert r.status_code == 302
    bid = db.execute("SELECT id FROM bookings").fetchone()[0]
    for act in ("confirm", "checkin", "weigh"):
        post(a, f"/admin/booking/{bid}/action", action=act)
    pages = [(f, "/farmer/"), (f, "/farmer/book"), (f, f"/farmer/booking/{bid}"),
             (a, "/admin/"), (a, "/admin/slots"), (a, f"/admin/booking/{bid}")]
    for client, url in pages:
        r = client.get(url)
        assert r.status_code == 200, url
        html = r.get_data(as_text=True)
        assert re.search(r"[\u0C80-\u0CFF]", html), url
        for english in ("Book a slot", "My bookings", "Log out", "Waiting in Queue", "Weighing / Inspection"):
            assert english not in re.sub(r"<[^>]+>", "", html), (url, english)
    assert "ಗೋಧಿ" in f.get("/farmer/").get_data(as_text=True)          # crop name shown in Kannada
    # Kannada notifications (stored as codes) and the same notification in English
    assert "ಬುಕಿಂಗ್" in f.get("/farmer/").get_data(as_text=True)
    f.set_cookie("lang", "en")
    assert "Booking SM" in f.get("/farmer/").get_data(as_text=True)


def test_legacy_english_notifications_still_translate(app):
    with app.test_request_context(headers=KN_HEADERS):
        assert "ಸ್ಲಾಟ್ ಬುಕ್ ಆಯಿತು" in i18n.note_text("Slot booked. Your token is SM1-0101-001.")
        assert "ಪಾವತಿ" in i18n.note_text("Booking SM1-0101-001: payment Completed")
        assert "ಖರೀದಿ ಪೂರ್ಣಗೊಂಡಿದೆ" in i18n.note_text("Booking SM1-0101-001: Procurement Completed")
        assert i18n.note_text("something else") == "something else"
