"""Tests sur une vraie base PostgreSQL jetable : variable NS_TEST_ADMIN_DSN (compte superutilisateur).

Exemple : NS_TEST_ADMIN_DSN="postgresql+psycopg://postgres@/postgres?host=/tmp&port=5510&client_encoding=utf8" pytest
"""
import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ADMIN_DSN = os.environ.get("NS_TEST_ADMIN_DSN")
PWD = "Motdepasse#2026"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def owner():
    if not ADMIN_DSN:
        pytest.skip("NS_TEST_ADMIN_DSN absent")
    db = f"ns_test_{uuid.uuid4().hex[:8]}"
    admin = create_engine(ADMIN_DSN, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE \"{db}\" ENCODING 'UTF8' TEMPLATE template0"))
    owner_url = make_url(ADMIN_DSN).set(database=db)
    api_url = owner_url.set(username="ns_api", password="test-api-password")
    os.environ.update({
        "NS_OWNER_DATABASE_URL": owner_url.render_as_string(hide_password=False),
        "NS_DATABASE_URL": api_url.render_as_string(hide_password=False),
        "NS_API_PASSWORD": "test-api-password",
        "NS_JWT_SECRET": "secret-de-test-" + "x" * 32,
        "NS_MFA_KEY": Fernet.generate_key().decode(),
    })
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(cfg, "head")
    engine = create_engine(os.environ["NS_OWNER_DATABASE_URL"])
    yield engine
    engine.dispose()
    from app.db.session import get_engine
    get_engine().dispose()
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE "{db}" WITH (FORCE)'))


def uid(n: str) -> str:
    return f"00000000-0000-0000-0000-{n.rjust(12, '0')}"


@pytest.fixture(scope="session")
def seed(owner):
    from app.cli import create_establishment, create_user

    create_establishment(owner, "A", "École A")
    create_establishment(owner, "B", "École B")
    users = [("A", "direction", "direction"), ("A", "direction_otp", "direction"), ("A", "teacher", "teacher"),
             ("A", "secretariat", "secretariat"), ("A", "parent", "parent"), ("A", "student1", "student"),
             ("A", "student_v1", "student"), ("A", "lock1", "parent"), ("A", "tmp", "parent"), ("A", "teacher2", "teacher"), ("B", "directionB", "direction")]
    for est, name, role in users:
        create_user(owner, est, name, role, PWD)
    with owner.begin() as c:  # un élève de collège relié à son compte
        c.execute(text("UPDATE establishment_settings SET student_accounts_enabled = true WHERE establishment_id = (SELECT id FROM establishments WHERE code='A')"))
        est = c.execute(text("SELECT id FROM establishments WHERE code='A'")).scalar_one()
        c.execute(text("INSERT INTO academic_years(id,establishment_id,label,start_date,end_date,is_current) VALUES (:y,:e,'26','2026-10-01','2027-06-30',true)"), {"y": uid("a2"), "e": est})
        c.execute(text("INSERT INTO cycles(id,establishment_id,code,name,display_order,allows_student_accounts) VALUES (:c,:e,'COL','Collège',3,true)"), {"c": uid("c1"), "e": est})
        c.execute(text("INSERT INTO levels(id,establishment_id,cycle_id,code,name,display_order) VALUES (:l,:e,:c,'6','6e',1)"), {"l": uid("d1"), "e": est, "c": uid("c1")})
        c.execute(text("INSERT INTO school_classes(id,establishment_id,level_id,academic_year_id,name) VALUES (:k,:e,:l,:y,'6A')"), {"k": uid("e1"), "e": est, "l": uid("d1"), "y": uid("a2")})
        c.execute(text("INSERT INTO students(id,establishment_id,matricule,first_name,last_name) VALUES (:s,:e,'1','x','y')"), {"s": uid("51"), "e": est})
        c.execute(text("INSERT INTO enrollments(establishment_id,student_id,academic_year_id,class_id,status) VALUES (:e,:s,:y,:k,'active')"), {"e": est, "s": uid("51"), "y": uid("a2"), "k": uid("e1")})
        c.execute(text("UPDATE students SET user_id=(SELECT id FROM users WHERE username='student1') WHERE id=:s"), {"s": uid("51")})
    return True


@pytest.fixture(scope="session")
def client(owner, seed):
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app, headers={"X-Access": "local"})


REMOTE = {"X-Access": "remote"}


def login(client, username, password=PWD, remote=False, otp=None):
    body = {"username": username, "password": password}
    if otp:
        body["otp"] = otp
    return client.post("/api/v1/auth/login", json=body, headers=REMOTE if remote else {})


def bearer(resp, remote=False):
    h = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    return {**h, **REMOTE} if remote else h


@pytest.fixture(scope="session")
def demo_accounts(owner):
    from app.demo import seed_demo
    from app.demo_accounts import seed_accounts

    url = os.environ["NS_OWNER_DATABASE_URL"]
    from tests.test_demo import verify_baseline
    assert seed_demo(url)
    verify_baseline(owner)
    return seed_accounts(url)
