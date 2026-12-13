"""flask --app app init-db  |  flask --app app seed"""
from datetime import date, timedelta

import click
from werkzeug.security import generate_password_hash

from app import db as dbm


def seed_demo(conn):
    """Clearly labelled DEMO data only."""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return False
    conn.execute("BEGIN")
    conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,?)",
                 ("Demo Admin", "9000000001", generate_password_hash("admin123"), "admin"))
    for i, nm in enumerate(["Demo Farmer 1", "Demo Farmer 2", "Demo Farmer 3"], start=2):
        conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,?)",
                     (nm, f"900000000{i}", generate_password_hash("demo123"), "farmer"))
    conn.execute("INSERT INTO centres (name, location, admin_id) VALUES (?,?,1)",
                 ("Demo APMC Yard", "Bengaluru, Karnataka (demo data)"))
    for d in range(3):
        day = (date.today() + timedelta(days=d)).isoformat()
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
        click.echo("Demo data created." if seed_demo(conn) else "Database already has users; nothing changed.")
        conn.close()
