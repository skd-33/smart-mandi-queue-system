"""flask --app app init-db  |  flask --app app seed"""
import os
from datetime import timedelta

import click
from werkzeug.security import generate_password_hash

from app import db as dbm
from app.db import now_dt


def seed_demo(conn, admin_pw="admin123"):
    """Clearly labelled DEMO data only."""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return False
    conn.execute("BEGIN")
    conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,?)",
                 ("Demo Admin", "9000000001", generate_password_hash(admin_pw), "admin"))
    for i, nm in enumerate(["Demo Farmer 1", "Demo Farmer 2", "Demo Farmer 3"], start=2):
        conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,?)",
                     (nm, f"900000000{i}", generate_password_hash("demo123"), "farmer"))
    conn.execute("INSERT INTO centres (name, location, admin_id) VALUES (?,?,1)",
                 ("Demo APMC Yard", "Bengaluru, Karnataka (demo data)"))
    for d in range(3):
        day = (now_dt().date() + timedelta(days=d)).isoformat()
        for start, end, cap in (("06:00", "08:00", 5), ("08:00", "10:00", 5), ("10:00", "12:00", 3)):
            conn.execute("INSERT INTO slots (centre_id, date, start, end, capacity) VALUES (1,?,?,?,?)",
                         (day, start, end, cap))
    conn.execute("COMMIT")
    return True


def register(app):
    @app.cli.command("init-db")
    def init_db_cmd():
        dbm.init_db(app.config["DATABASE"])
        click.echo("Database ready.")

    @app.cli.command("seed")
    def seed_cmd():
        dbm.init_db(app.config["DATABASE"])
        conn = dbm.connect(app.config["DATABASE"])
        pw = os.environ.get("ADMIN_PASSWORD", "admin123")  # set ADMIN_PASSWORD when deploying
        click.echo("Demo data created." if seed_demo(conn, pw) else "Database already has users; nothing changed.")
        conn.close()

    @app.cli.command("create-admin")
    @click.option("--phone", prompt=True)
    @click.option("--name", prompt=True)
    @click.option("--centre", prompt="Centre name")
    @click.option("--location", prompt=True)
    @click.password_option()
    def create_admin(phone, name, centre, location, password):
        """Create a centre administrator (admins cannot self-register)."""
        dbm.init_db(app.config["DATABASE"])
        conn = dbm.connect(app.config["DATABASE"])
        cur = conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,'admin')",
                           (name, phone, generate_password_hash(password)))
        conn.execute("INSERT INTO centres (name, location, admin_id) VALUES (?,?,?)", (centre, location, cur.lastrowid))
        conn.close()
        click.echo("Admin created.")
