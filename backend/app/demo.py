"""Jeux de démonstration réservés aux bases locales dédiées."""
import os
import base64
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from datetime import date, timedelta

import psycopg
from psycopg.types.json import Jsonb
from sqlalchemy.engine import make_url

COLLEGE = ("COL", "Collège", "6e 5e 4e 3e")
CYCLES = [
    ("MAT", "Maternelle", "PS MS GS"),
    ("PRI", "Primaire", "CI CP CE1 CE2 CM1 CM2"),
    COLLEGE,
    ("LYC", "Lycée", "2nde 1re Terminale"),
]


def demo_identity(code):
    if code == "DEMO-A":
        color, accent, initials, motto = "#10514d", "#ed842f", "CS", "Apprendre et grandir ensemble"
    else:
        color, accent, initials, motto = "#263d77", "#e5ac41", "CH", "Ouvrir de nouveaux horizons"
    image = Image.new("RGB", (160, 160), "white")
    pen = ImageDraw.Draw(image)
    pen.rounded_rectangle((8, 8, 151, 151), radius=38, fill=color)
    pen.line((42, 117, 118, 117), fill=accent, width=8)
    pen.text((80, 72), initials, font=ImageFont.load_default(size=58), fill="white", anchor="mm")
    data = BytesIO()
    image.save(data, format="PNG")
    return dict(color=color, accent=accent, motto=motto, white_label=code=="DEMO-B",
                logo="data:image/png;base64," + base64.b64encode(data.getvalue()).decode())


def populate(db, code, name, cycles, periods, scale, sections, size, teachers, pattern):
    def new(query, *args):
        return db.execute(query + " RETURNING id", args).fetchone()[0]

    school = new("INSERT INTO establishments(code,name) VALUES (%s,%s)", code, name)
    db.execute("""UPDATE establishment_settings SET matricule_pattern=%s, settings=%s
                  WHERE establishment_id=%s""", (pattern, Jsonb({"demo": True, "configuration": demo_identity(code)}), school))
    start, end = date(2026, 10, 1), date(2027, 6, 30)
    year = new("""INSERT INTO academic_years(establishment_id,label,start_date,end_date,is_current)
                  VALUES (%s,'2026-2027',%s,%s,true)""", school, start, end)
    kind, label = ("term", "Trimestre") if periods == 3 else ("semester", "Semestre")
    days = (end - start).days + 1
    for i in range(periods):
        db.execute("""INSERT INTO academic_periods(establishment_id,academic_year_id,name,
                      period_type,sequence_no,start_date,end_date) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                   (school, year, f"{label} {i+1}", kind, i+1,
                    start + timedelta(days=days*i//periods),
                    start + timedelta(days=days*(i+1)//periods-1)))
    db.execute("""INSERT INTO teachers(establishment_id,employee_number)
                  SELECT %s, 'ENS-' || n FROM generate_series(1,%s::int) n""", (school, teachers))
    for rank, (key, title, levels) in enumerate(cycles, 1):
        mode = "competency" if key == "MAT" else "numeric"
        cycle = new("""INSERT INTO cycles(establishment_id,code,name,display_order,assessment_mode)
                       VALUES (%s,%s,%s,%s,%s)""", school, key, title, rank, mode)
        if mode == "numeric":
            db.execute("""INSERT INTO grading_schemes(establishment_id,cycle_id,name,scale_max,is_default)
                          VALUES (%s,%s,%s,%s,true)""", (school, cycle, f"Sur {scale}", scale))
        for order, level in enumerate(levels.split(), 1):
            lid = new("""INSERT INTO levels(establishment_id,cycle_id,code,name,display_order)
                         VALUES (%s,%s,%s,%s,%s)""", school, cycle, level, level, order)
            for letter in (sections if key == "COL" else "A"):
                group = f"{level} {letter}"
                cid = new("""INSERT INTO school_classes(establishment_id,level_id,academic_year_id,name,capacity)
                             VALUES (%s,%s,%s,%s,%s)""", school, lid, year, group, size+5)
                db.execute("""WITH added AS (
                    INSERT INTO students(establishment_id,matricule,first_name,last_name)
                    SELECT %s,next_matricule(%s,2026),'Élève ' || n,%s
                    FROM generate_series(1,%s::int) n RETURNING id)
                    INSERT INTO enrollments(establishment_id,student_id,academic_year_id,class_id,enrollment_date,status)
                    SELECT %s,id,%s,%s,%s,'active' FROM added""",
                    (school, school, f"Démo {code} {group}", size, school, year, cid, start))


def seed_demo(url):
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(dsn) as db:
        if not db.info.dbname.startswith(("ns_demo_", "ns_test_")):
            raise ValueError("Base dédiée ns_demo_* ou ns_test_* requise")
        db.execute("LOCK TABLE establishments IN SHARE ROW EXCLUSIVE MODE")
        existing = dict(db.execute("""SELECT code, settings->>'demo'
            FROM establishments e LEFT JOIN establishment_settings s ON s.establishment_id=e.id
            WHERE code IN ('DEMO-A','DEMO-B')""").fetchall())
        if existing == {"DEMO-A": "true", "DEMO-B": "true"}:
            return False
        if existing:
            raise ValueError("Codes occupés ou démonstration incomplète")
        populate(db, "DEMO-A", "Complexe Scolaire NigerSCHOOL Démo", CYCLES,
                 3, 20, "AB", 25, 35, "NSD-{YYYY}-{NNNN}")
        populate(db, "DEMO-B", "Collège Horizon Démo", [COLLEGE],
                 2, 100, "A", 20, 8, "HOR/{YY}/{NNNN}")
        return True


if __name__ == "__main__":
    print("Écoles créées" if seed_demo(os.environ["NS_OWNER_DATABASE_URL"]) else "Déjà présentes")
