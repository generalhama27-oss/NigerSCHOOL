import os

from sqlalchemy import text

from app.db.session import tenant_session
from app.demo import seed_demo


def test_demo(owner, demo_accounts):
    url = os.environ["NS_OWNER_DATABASE_URL"]
    assert not seed_demo(url)
    assert len(demo_accounts) == 19


def verify_baseline(owner):
    with owner.connect() as db:
        ids = dict(db.execute(text("SELECT code,id FROM establishments")).all())
    for code, counts, scale, prefix in [
        ("DEMO-A", (500, 500, 35, 20, 4, 3), 20, "NSD-2026-"),
        ("DEMO-B", (80, 80, 8, 4, 1, 2), 100, "HOR/26/"),
    ]:
        with tenant_session(ids[code]) as s:
            for table, count in zip(("students", "enrollments", "teachers", "school_classes",
                                     "cycles", "academic_periods"), counts, strict=True):
                assert s.execute(text(f"SELECT establishment_id,count(*) FROM {table} GROUP BY 1")).all() == [(ids[code], count)]
            assert s.scalars(text("SELECT DISTINCT scale_max FROM grading_schemes")).all() == [scale]
            assert s.scalar(text("SELECT bool_and(starts_with(matricule,:p)) FROM students"), {"p": prefix})


def test_demo_accounts(owner, client, monkeypatch, demo_accounts):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "student_access_v2", True)
    from app.demo_accounts import seed_accounts
    from tests.conftest import login, bearer

    url = os.environ["NS_OWNER_DATABASE_URL"]
    seed_demo(url)
    credentials = demo_accounts
    assert len(set(credentials.values())) == len(credentials) == 19
    assert seed_accounts(url) == {}
    assert login(client, "demo.super_admin", credentials["demo.super_admin"]).status_code == 403
    for prefix, total, families in [("demo-a", 500, 300), ("demo-b", 80, 48)]:
        with owner.connect() as db:
            school = db.scalar(text("SELECT id FROM establishments WHERE code=:c"), {"c": prefix.upper()})
        for role in ("direction", "cycle_manager", "secretariat", "supervisor", "accountant",
                     "teacher", "student", "parent", "parent2"):
            name = f"{prefix}.{role}"
            response = login(client, name, credentials[name])
            assert response.status_code == 200
            profile = client.get("/api/v1/me", headers=bearer(response)).json()
            assert profile["roles"] == [role.rstrip("2")]
            assert profile["establishment_id"] == str(school)
        with tenant_session(school) as s:
            assert s.scalar(text("SELECT count(*) FROM parents")) == families * 3 // 2
            assert s.scalar(text("SELECT count(*) FROM parents WHERE user_id IS NOT NULL")) == 2
            assert s.scalar(text("SELECT count(*) FROM staff")) == 5
            assert s.scalar(text("SELECT count(user_id) FROM teachers")) == 1
            assert s.scalar(text("SELECT count(user_id) FROM students")) == 1
            assert s.execute(text("""SELECT count(*),count(DISTINCT student_id),count(DISTINCT parent_id)
                FROM student_parents WHERE is_primary_contact AND is_legal_guardian""")).one() == (total,total,families)




def test_v21_schema(owner):
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM pg_policies WHERE schemaname='public' AND tablename IN ('assignments','assignment_completions') AND policyname='p_tenant'")) == 2
        assert not db.scalar(text("SELECT bool_or(infirmary_enabled) FROM establishment_settings"))
