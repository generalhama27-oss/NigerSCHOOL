import os

from sqlalchemy import text

from app.db.session import tenant_session
from app.demo import seed_demo


def test_demo(owner):
    url = os.environ["NS_OWNER_DATABASE_URL"]
    assert seed_demo(url)
    assert not seed_demo(url)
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
