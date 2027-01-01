import os
import secrets

from flask import Flask, flash, redirect, request, session, url_for

from app import db as dbm
from app.i18n import tr


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    prod = os.environ.get("APP_ENV") == "production"
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.environ.get("DATABASE_PATH") or os.path.join(app.instance_path, "smartmandi.sqlite"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=prod,
        SHOW_DEMO_LOGINS=not prod,
    )
    if test_config:
        app.config.update(test_config)
    if prod:
        if app.config["SECRET_KEY"] in ("dev-only-change-me", "change-me", ""):
            raise RuntimeError("Set a strong SECRET_KEY environment variable in production.")
        from werkzeug.middleware.proxy_fix import ProxyFix  # behind the host's HTTPS proxy
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)
    if not os.path.exists(app.config["DATABASE"]):
        dbm.init_db(app.config["DATABASE"])
    app.teardown_appcontext(dbm.close_db)
    from app.sessions import RoleSessionInterface
    app.session_interface = RoleSessionInterface()

    # --- CSRF protection for every POST ---
    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            token = session.get("csrf")
            if not token or not secrets.compare_digest(token, request.form.get("csrf_token", "")):
                # Usually a stale tab: another tab logged in/out, which replaces the shared session cookie.
                flash(tr("Your session changed (for example you logged in or out in another tab). "
                         "Nothing was saved - please try again."), "error")
                owner = request.path.startswith("/admin")  # flash lives in that area's own session cookie
                return redirect(url_for("admin.dashboard" if owner else "auth.index"))

    @app.context_processor
    def inject_helpers():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        from app.services import status as st
        return {"csrf_token": session["csrf"], "LABELS": st.LABELS, "TIMELINE": st.TIMELINE}

    from app import i18n
    i18n.init_app(app)

    from app.routes import admin, auth, farmer
    app.register_blueprint(auth.bp)
    app.register_blueprint(farmer.bp)
    app.register_blueprint(admin.bp)

    from app import cli
    cli.register(app)
    return app
