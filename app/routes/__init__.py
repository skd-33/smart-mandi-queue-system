from functools import wraps

from flask import abort, g, redirect, session, url_for

from app.db import get_db


def current_user():
    uid = session.get("user_id")
    if uid is None:
        return None
    if "user" not in g:
        g.user = get_db().execute("SELECT id, name, phone, role FROM users WHERE id = ?", (uid,)).fetchone()
    return g.user


def login_required(role):
    """Role checks are enforced on the server for every protected route."""
    def deco(view):
        @wraps(view)
        def wrapped(*a, **kw):
            u = current_user()
            if u is None:
                return redirect(url_for("auth.admin_login" if role == "admin" else "auth.login"))
            if u["role"] != role:
                abort(403)
            return view(*a, **kw)
        return wrapped
    return deco
