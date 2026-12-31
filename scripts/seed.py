"""Create demo data:  python scripts/seed.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app, db as dbm
from app.cli import seed_demo

app = create_app()
conn = dbm.connect(app.config["DATABASE"])
import os
print("Demo data created." if seed_demo(conn, os.environ.get("ADMIN_PASSWORD", "admin123")) else "Database already has users; nothing changed.")
print("Admin  : 9000000001 / admin123\nFarmers: 9000000002..4 / demo123")
