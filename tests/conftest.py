import pytest

from app import create_app, db as dbm
from app.cli import seed_demo


@pytest.fixture()
def app(tmp_path):
    path = str(tmp_path / "test.sqlite")
    app = create_app({"TESTING": True, "DATABASE": path, "SECRET_KEY": "test"})
    conn = dbm.connect(path)
    seed_demo(conn)
    conn.close()
    return app


@pytest.fixture()
def db(app):
    conn = dbm.connect(app.config["DATABASE"])
    yield conn
    conn.close()


@pytest.fixture()
def client(app):
    return app.test_client()


ADMIN = {"id": 1, "role": "admin"}
F1 = {"id": 2, "role": "farmer"}
F2 = {"id": 3, "role": "farmer"}


def csrf(client):
    client.get("/login")
    with client.session_transaction() as s:
        return s["csrf"]


def login(client, phone, pw):
    return client.post("/login", data={"phone": phone, "password": pw, "csrf_token": csrf(client)})


def post(client, url, **data):
    csrf(client)
    with client.session_transaction() as s:
        data["csrf_token"] = s.get("csrf", "")
    return client.post(url, data=data)


def first_slot(db, cap=None):
    q = "SELECT id FROM slots ORDER BY date, start"
    return db.execute(q).fetchone()["id"]
