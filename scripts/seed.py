"""Create initial data:  python scripts/seed.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app, db as dbm
from app.cli import WEAK_PASSWORDS, seed_demo

prod = os.environ.get("APP_ENV") == "production"
custom_pw = os.environ.get("ADMIN_PASSWORD", "")

if prod and custom_pw in WEAK_PASSWORDS:
    print("Error: set a strong ADMIN_PASSWORD environment variable before seeding in production.", file=sys.stderr)
    sys.exit(1)

app = create_app()
conn = dbm.connect(app.config["DATABASE"])
try:
    if prod:
        created = seed_demo(conn, custom_pw, include_demo_farmers=False)
        print(
            "Admin account, centre, and slots created (no demo farmer accounts in production)."
            if created else "Database already has users; nothing changed."
        )
    else:
        created = seed_demo(conn, custom_pw or "admin123", include_demo_farmers=True)
        print("Demo data created." if created else "Database already has users; nothing changed.")
        if created:
            if custom_pw:
                print("Admin  : 9000000001 / (custom ADMIN_PASSWORD)\nFarmers: 9000000002 / manjunath@123, 9000000003 / basavaraj@123, 9000000004 / lakshmi@123")
            else:
                print("Admin  : 9000000001 / admin123\nFarmers: 9000000002 / manjunath@123, 9000000003 / basavaraj@123, 9000000004 / lakshmi@123")
finally:
    conn.close()
