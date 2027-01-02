"""Complément des deux écoles de démonstration, sans identifiants en dur."""
import os
import secrets

import psycopg
from sqlalchemy.engine import make_url

from app.core.security import hash_password

STAFF = {
    "direction": "Direction",
    "cycle_manager": "Responsable de cycle",
    "secretariat": "Secrétariat",
    "supervisor": "Surveillance",
    "accountant": "Comptabilité",
}


def account(db, school, username, role, credentials):
    password = secrets.token_urlsafe(21)
    uid = db.execute("""INSERT INTO users(establishment_id,username,password_hash)
                        VALUES (%s,%s,%s) RETURNING id""",
                     (school, username, hash_password(password))).fetchone()[0]
    db.execute("""INSERT INTO user_roles(user_id,role_id,establishment_id)
                  VALUES (%s,(SELECT id FROM roles WHERE code=%s),%s)""",
               (uid, role, school))
    credentials[username] = password
    return uid


def school_accounts(db, school, prefix, credentials):
    def create(role, suffix=""):
        return account(db, school, f"{prefix}.{role}{suffix}", role, credentials)

    for role, title in STAFF.items():
        db.execute("""INSERT INTO staff(establishment_id,user_id,employee_number,job_title)
                      VALUES (%s,%s,%s,%s)""", (school, create(role), role, title))
    db.execute("""INSERT INTO cycle_reviewers SELECT c.establishment_id,u.id,c.id FROM cycles c
        JOIN users u ON u.establishment_id=c.establishment_id WHERE c.establishment_id=%s AND u.username=%s""",
        (school,prefix+".cycle_manager"))
    teacher = db.execute("""UPDATE teachers SET user_id=%s WHERE establishment_id=%s
                            AND employee_number='ENS-1' AND user_id IS NULL RETURNING id""",
                         (create("teacher"), school)).fetchone()
    if not teacher:
        raise ValueError("Fiche ENS-1 absente ou déjà associée")
    db.execute("""UPDATE establishment_settings SET student_accounts_enabled=true
                  WHERE establishment_id=%s""", (school,))
    db.execute("""UPDATE cycles SET allows_student_accounts=true
                  WHERE establishment_id=%s AND code IN ('COL','LYC')""", (school,))
    children = db.execute("""SELECT s.id FROM students s JOIN enrollments e ON e.student_id=s.id
        JOIN school_classes c ON c.id=e.class_id JOIN levels l ON l.id=c.level_id
        JOIN cycles y ON y.id=l.cycle_id
        WHERE s.establishment_id=%s AND e.status='active'
        ORDER BY (y.code='COL') DESC, s.matricule""", (school,)).fetchall()
    if len(children) < 3:
        raise ValueError("Effectifs de démonstration incomplets")
    linked = db.execute("UPDATE students SET user_id=%s WHERE id=%s AND user_id IS NULL RETURNING id",
               (create("student"), children[0][0])).fetchone()
    if not linked:
        raise ValueError("Compte élève absent")

    # Quatre enfants sur cinq forment deux fratries, le cinquième est enfant unique.
    family = 0
    for start in range(0, len(children), 5):
        for offset in (0, 2, 4):
            group = children[start+offset:start+min(offset+2, 5)]
            if not group:
                continue
            family += 1
            for index, relationship in enumerate(("mère", "père") if family % 2 else ("tuteur",)):
                uid = create("parent", "" if family == 1 else "2") if family <= 2 and not index else None
                pid = db.execute("""INSERT INTO parents(establishment_id,user_id,first_name,last_name,phone)
                    VALUES (%s,%s,%s,%s,%s) RETURNING id""",
                    (school, uid, relationship.capitalize(), f"Famille {prefix} {family:03}",
                     f"FICTIF-{prefix}-{family:03}-{index}")).fetchone()[0]
                for child, in group:
                    db.execute("""INSERT INTO student_parents(establishment_id,student_id,parent_id,
                        relationship,is_legal_guardian,is_primary_contact) VALUES (%s,%s,%s,%s,true,%s)""",
                        (school, child, pid, relationship, index == 0))


def teacher_workspace(db, school):
    """Préparer la première séance sur les nouvelles bases ns_demo_ uniquement."""
    lesson = db.execute("""WITH subject AS (
        INSERT INTO subjects(establishment_id,code,name) VALUES (%s,'T103','Mathématiques') RETURNING id
    ), link AS (
        INSERT INTO class_subjects(establishment_id,class_id,subject_id,coefficient,weekly_hours)
        SELECT c.establishment_id,c.id,s.id,1,2 FROM school_classes c CROSS JOIN subject s
        WHERE c.establishment_id=%s AND c.name='4e A' RETURNING *
    )
    INSERT INTO teaching_assignments(establishment_id,teacher_id,class_id,subject_id,academic_year_id)
    SELECT l.establishment_id,t.id,l.class_id,l.subject_id,c.academic_year_id FROM link l
    JOIN teachers t ON t.establishment_id=l.establishment_id AND t.employee_number='ENS-1'
    JOIN school_classes c ON c.id=l.class_id RETURNING id""",(school,school)).fetchone()[0]
    db.execute("""INSERT INTO timetable_slots(establishment_id,teacher_id,class_id,subject_id,
        academic_year_id,day_of_week,start_time,end_time)
        SELECT establishment_id,teacher_id,class_id,subject_id,academic_year_id,5,'15:00','16:00'
        FROM teaching_assignments WHERE id=%s""",(lesson,))
    db.execute("""UPDATE establishment_settings SET settings=jsonb_set(settings,'{configuration,modules}',
        coalesce(settings #> '{configuration,modules}','[]'::jsonb) || '["assignments"]'::jsonb)
        WHERE establishment_id=%s""",(school,))


def seed_accounts(url):
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    credentials = {}
    with psycopg.connect(dsn) as db:
        if not db.info.dbname.startswith(("ns_demo_", "ns_test_")):
            raise ValueError("Base de démonstration ou de test requise")
        rows = db.execute("""SELECT e.id,e.code,s.settings FROM establishments e
            JOIN establishment_settings s ON s.establishment_id=e.id
            WHERE e.code IN ('DEMO-A','DEMO-B') ORDER BY e.code FOR UPDATE""").fetchall()
        if len(rows) != 2 or not all(settings.get("demo") is True for _, _, settings in rows):
            raise ValueError("Exécuter python -m app.demo sur une base dédiée")
        markers = [settings.get("demo_accounts") for _, _, settings in rows]
        if markers == [True, True]:
            return {}
        if any(markers):
            raise ValueError("Jeu de comptes partiel")
        for school, code, _ in rows:
            school_accounts(db, school, code.lower(), credentials)
            if db.info.dbname.startswith("ns_demo_"):
                teacher_workspace(db, school)
            db.execute("""UPDATE establishment_settings SET settings=settings || '{"demo_accounts":true}'
                          WHERE establishment_id=%s""", (school,))
            db.execute("""INSERT INTO portal_admins(user_id,establishment_id)
                          SELECT id,establishment_id FROM users WHERE username=%s""",
                       (code.lower() + ".direction",))
        account(db, None, "demo.super_admin", "super_admin", credentials)
    return credentials


if __name__ == "__main__":
    accounts = seed_accounts(os.environ["NS_OWNER_DATABASE_URL"])
    for name, password in accounts.items():
        print(name, password)
