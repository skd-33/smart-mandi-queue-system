import re
import secrets

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_db
from app.i18n import tr
from app.routes import current_user

bp = Blueprint("auth", __name__)


@bp.app_context_processor
def inject_user():
    return {"user": current_user()}


@bp.route("/")
def index():
    u = current_user()
    if u is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for("admin.dashboard" if u["role"] == "admin" else "farmer.home"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user() is not None:
        return redirect(url_for("auth.index"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        pw = request.form.get("password", "")
        err = None
        if len(name) < 2:
            err = "Enter your name."
        elif not re.fullmatch(r"[6-9]\d{9}", phone):
            err = "Enter a valid 10-digit mobile number."
        elif len(pw) < 6:
            err = "Password must have at least 6 characters."
        if err is None:
            db = get_db()
            if db.execute("SELECT 1 FROM users WHERE phone = ?", (phone,)).fetchone():
                err = "This mobile number is already registered."
            else:
                db.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,'farmer')",
                           (name, phone, generate_password_hash(pw)))
                flash(tr("Registered. Please log in."), "ok")
                return redirect(url_for("auth.login"))
        flash(tr(err), "error")
    return render_template("register.html")


def _home(user):
    return redirect(url_for("admin.dashboard" if user["role"] == "admin" else "farmer.home"))


def _login(role):
    # Farmers and mandi owners use separate login pages AND separate session cookies (see app/sessions.py),
    # so both can be open in one browser. A user who is already logged in here goes straight to their home page.
    u = current_user()
    if u is not None:
        return _home(u)
    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        row = get_db().execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if row is None or not check_password_hash(row["password_hash"], request.form.get("password", "")):
            flash(tr("Wrong mobile number or password."), "error")
        elif row["role"] != role:
            flash(tr("This is a mandi owner account. Please use the Mandi owner login." if row["role"] == "admin"
                     else "This is a farmer account. Please use the Farmer login."), "error")
        else:
            session.clear()
            session["user_id"] = row["id"]
            session["csrf"] = secrets.token_hex(16)
            return _home(row)
    return render_template("login.html", role=role)


@bp.route("/login", methods=["GET", "POST"])
def login():
    return _login("farmer")


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    return _login("admin")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return redirect(url_for("auth.admin_login"))
