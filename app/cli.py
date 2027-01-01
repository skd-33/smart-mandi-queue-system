"""flask --app app init-db  |  flask --app app seed"""
import os
from datetime import timedelta

import click
from werkzeug.security import generate_password_hash

from app import db as dbm
from app.db import now_dt


WEAK_PASSWORDS = ("", "admin123", "change-me", "pick-a-strong-one")

# Demo farmers: common Karnataka names, password = first name in lower case + "@123". Demo use only.
DEMO_FARMERS = (("Manjunath Gowda", "9000000002"), ("Basavaraj Patil", "9000000003"), ("Lakshmi Naik", "9000000004"))


def demo_password(name):
    return name.split()[0].lower() + "@123"


def seed_demo(conn, admin_pw="admin123", include_demo_farmers=True):
    """Seed initial data. Demo farmer accounts are only created when include_demo_farmers=True."""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return False
    admin_name = "Demo Admin" if include_demo_farmers else "Centre Admin"
    centre_location = "Bengaluru, Karnataka (demo data)" if include_demo_farmers else "Bengaluru, Karnataka"
    conn.execute("BEGIN")
    conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,?)",
                 (admin_name, "9000000001", generate_password_hash(admin_pw), "admin"))
    if include_demo_farmers:
        for nm, phone in DEMO_FARMERS:
            conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,?)",
                         (nm, phone, generate_password_hash(demo_password(nm)), "farmer"))
    conn.execute("INSERT INTO centres (name, location, admin_id) VALUES (?,?,1)",
                 ("Demo APMC Yard" if include_demo_farmers else "APMC Yard", centre_location))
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
        prod = os.environ.get("APP_ENV") == "production"
        pw = os.environ.get("ADMIN_PASSWORD", "")
        if prod and pw in WEAK_PASSWORDS:
            raise click.ClickException(
                "Set a strong ADMIN_PASSWORD environment variable before seeding in production."
            )
        conn = dbm.connect(app.config["DATABASE"])
        try:
            if prod:
                created = seed_demo(conn, pw, include_demo_farmers=False)
                click.echo(
                    "Admin account, centre, and slots created (no demo farmer accounts in production)."
                    if created else "Database already has users; nothing changed."
                )
            else:
                created = seed_demo(conn, pw or "admin123", include_demo_farmers=True)
                click.echo("Demo data created." if created else "Database already has users; nothing changed.")
        finally:
            conn.close()

    @app.cli.command("seed-farmers")
    def seed_farmers_cmd():
        """Add the 3 demo farmers (Karnataka names, password firstname@123) if they are missing. Safe to repeat."""
        dbm.init_db(app.config["DATABASE"])
        conn = dbm.connect(app.config["DATABASE"])
        try:
            for nm, phone in DEMO_FARMERS:
                if conn.execute("SELECT 1 FROM users WHERE phone = ?", (phone,)).fetchone():
                    click.echo(f"{nm} ({phone}): already exists")
                    continue
                conn.execute("INSERT INTO users (name, phone, password_hash, role) VALUES (?,?,?,'farmer')",
                             (nm, phone, generate_password_hash(demo_password(nm))))
                click.echo(f"{nm}: {phone} / {demo_password(nm)}")
        finally:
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
