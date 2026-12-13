import os
import secrets

from flask import Flask, abort, request, session

from app import db as dbm


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "smartmandi.sqlite"),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)
    if not os.path.exists(app.config["DATABASE"]):
        dbm.init_db(app.config["DATABASE"])
    app.teardown_appcontext(dbm.close_db)

    # --- CSRF protection for every POST ---
    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            token = session.get("csrf")
            if not token or token != request.form.get("csrf_token"):
                abort(400, "Invalid or missing CSRF token.")

    @app.context_processor
    def inject_helpers():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        from app.services import status as st
        return {"csrf_token": session["csrf"], "LABELS": st.LABELS, "TIMELINE": st.TIMELINE}

    from app.routes import admin, auth, farmer
    app.register_blueprint(auth.bp)
    app.register_blueprint(farmer.bp)
    app.register_blueprint(admin.bp)

    from app import cli
    cli.register(app)
    return app
