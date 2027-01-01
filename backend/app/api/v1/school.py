"""Scolarité. Chaque commande s'exécute dans la transaction de l'école du jeton."""
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.exc import IntegrityError

from app.api.v1.configuration import run
from app.api.v1.portal import audit
from app.deps import Ctx, require_roles

router = APIRouter(tags=["school"])
Write = Annotated[Ctx, Depends(require_roles("secretariat"))]
Family = Annotated[Ctx, Depends(require_roles("secretariat", "direction"))]
Readers = {"direction", "secretariat", "cycle_manager", "accountant", "supervisor"}
Read = Annotated[Ctx, Depends(require_roles(*Readers, "teacher"))]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Person(Form):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class Student(Person):
    birth_date: date | None = None

    @model_validator(mode="after")
    def birth(self):
        if self.birth_date and self.birth_date > date.today():
            raise ValueError("future_birth")
        return self


class Parent(Person):
    phone: str = Field(min_length=3, max_length=40)


class Link(Form):
    parent: UUID | Parent
    relationship: str = Field(min_length=1, max_length=40)
    legal: bool
    primary: bool


class Record(Form):
    student: Student
    guardians: list[Link] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def family(self):
        if sum(g.primary for g in self.guardians) != 1 or not any(g.legal for g in self.guardians):
            raise ValueError("invalid_family")
        return self


class Enrollment(Form):
    class_id: UUID
    student: UUID | Record


class Year(Form):
    start: date
    end: date


def get(ctx, sql, **params):
    row = run(ctx, sql, **params).mappings().first()
    if not row:
        raise HTTPException(404, "not_found")
    return row


def restricted(ctx):
    return not ctx.roles.intersection(Readers - {"cycle_manager"})


@router.get("/students")
def students(ctx: Read):
    return run(ctx, """SELECT s.id,s.matricule,s.first_name,s.last_name,
        e.status,c.name AS class_name,y.label AS year,c.id AS class_id
        FROM students s JOIN enrollments e ON e.student_id=s.id
        JOIN school_classes c ON c.id=e.class_id JOIN academic_years y ON y.id=e.academic_year_id
        WHERE s.establishment_id=:e AND (e.status IN ('active','completed','pending') OR (e.status='transferred' AND e.destination IS NOT NULL AND NOT :restricted)) AND (NOT :restricted OR teacher_teaches_class(:uid,c.id) OR reviews_cycle(:uid,(SELECT cycle_id FROM levels WHERE id=c.level_id)))
        ORDER BY y.start_date DESC,s.last_name,s.first_name,s.matricule""",
        restricted=restricted(ctx), uid=ctx.user.id).mappings().all()


@router.get("/school-classes")
def classes(ctx: Read):
    return run(ctx, """SELECT c.id,c.name,y.status='archived' AS archived,c.capacity,y.label AS year,y.is_current,
        count(e.id) AS occupied FROM school_classes c JOIN academic_years y ON c.academic_year_id=y.id
        LEFT JOIN enrollments e ON e.class_id=c.id AND e.status IN ('active','pending')
        WHERE c.establishment_id=:e AND c.status='active' AND y.status IN ('active','archived')
        AND (NOT :restricted OR teacher_teaches_class(:uid,c.id) OR reviews_cycle(:uid,(SELECT cycle_id FROM levels WHERE id=c.level_id)))
        GROUP BY c.id,y.id ORDER BY y.start_date DESC,c.name""",
        restricted=restricted(ctx), uid=ctx.user.id).mappings().all()


@router.get("/parents")
def parents(ctx: Family):
    return run(ctx, """SELECT p.id,p.user_id IS NOT NULL AS local_account,p.linked_user IS NOT NULL AS linked,p.first_name,p.last_name,p.phone,
        count(sp.student_id) AS children FROM parents p
        LEFT JOIN student_parents sp ON sp.parent_id=p.id
        WHERE p.establishment_id=:e AND p.status='active'
        GROUP BY p.id ORDER BY p.last_name,p.first_name""").mappings().all()


@router.put("/parents/{pid}")
def update_parent(pid: UUID, data: Parent, ctx: Write):
    get(ctx, """UPDATE parents SET first_name=:first_name,last_name=:last_name,phone=:phone
        WHERE establishment_id=:e AND id=:pid RETURNING id""", pid=pid, **data.model_dump())
    audit(ctx, "parent_updated", pid, {})
    return {"id": pid}


@router.get("/students/{sid}")
def detail(sid: UUID, ctx: Read):
    history = run(ctx, """SELECT e.id AS enrollment_id,e.class_id,y.label AS year,c.name AS class_name,e.status,e.enrollment_date
        FROM enrollments e JOIN school_classes c ON c.id=e.class_id
        JOIN academic_years y ON y.id=e.academic_year_id WHERE e.student_id=:sid
        AND (NOT :restricted OR teacher_teaches_class(:uid,c.id) OR reviews_cycle(:uid,(SELECT cycle_id FROM levels WHERE id=c.level_id))) ORDER BY y.start_date DESC,(e.status='active') DESC,e.enrollment_date DESC""",
        sid=sid, restricted=restricted(ctx), uid=ctx.user.id).mappings().all()
    if not history:
        raise HTTPException(404, "not_found")
    row = get(ctx, """SELECT id,matricule,first_name,last_name,birth_date,portrait IS NOT NULL AS has_photo FROM students
        WHERE id=:sid AND establishment_id=:e""", sid=sid)
    links = []
    if ctx.roles.intersection({"direction", "secretariat"}):
        links = run(ctx, """SELECT parent_id AS parent,relationship,is_legal_guardian AS legal,
            is_primary_contact AS "primary" FROM student_parents WHERE student_id=:sid
            ORDER BY is_primary_contact DESC,parent_id""", sid=sid).mappings().all()
    return dict(**row, history=history, guardians=links)


def link_family(ctx, sid, links):
    seen = set()
    for g in links:
        if isinstance(g.parent, UUID):
            pid = get(ctx, """SELECT id FROM parents WHERE id=:pid AND establishment_id=:e
                AND status='active'""", pid=g.parent)["id"]
        else:
            pid = run(ctx, """INSERT INTO parents(establishment_id,first_name,last_name,phone)
                VALUES (:e,:first_name,:last_name,:phone) RETURNING id""", **g.parent.model_dump()).scalar_one()
        if pid in seen:
            raise HTTPException(422, "duplicate_parent")
        seen.add(pid)
        run(ctx, """INSERT INTO student_parents(establishment_id,student_id,parent_id,relationship,
            is_legal_guardian,is_primary_contact) VALUES (:e,:sid,:pid,:label,:legal,:main)
            ON CONFLICT (student_id,parent_id) DO UPDATE SET relationship=excluded.relationship,
            is_legal_guardian=excluded.is_legal_guardian,is_primary_contact=excluded.is_primary_contact""",
            sid=sid, pid=pid, label=g.relationship, legal=g.legal, main=g.primary)


@router.put("/students/{sid}")
def update_student(sid: UUID, data: Record, ctx: Write):
    get(ctx, """UPDATE students SET first_name=:first_name,last_name=:last_name,birth_date=:birth_date
        WHERE id=:sid AND establishment_id=:e RETURNING id""", sid=sid, **data.student.model_dump())
    keep = [g.parent for g in data.guardians if isinstance(g.parent, UUID)]
    run(ctx, """DELETE FROM student_parents WHERE student_id=:sid
        AND NOT (parent_id=ANY(CAST(:keep AS uuid[])))""", sid=sid, keep=keep)
    link_family(ctx, sid, data.guardians)
    audit(ctx, "student_updated", sid, {})
    return detail(sid, ctx)


@router.post("/enrollments", status_code=201)
def enroll(data: Enrollment, ctx: Write):
    group = get(ctx, """SELECT c.capacity,y.id,y.start_date FROM school_classes c
        JOIN academic_years y ON y.id=c.academic_year_id WHERE c.id=:cid AND c.establishment_id=:e
        AND y.status='active' AND c.status='active' FOR UPDATE OF c FOR SHARE OF y""", cid=data.class_id)
    count = run(ctx, """SELECT count(*) FROM enrollments WHERE class_id=:cid
        AND status IN ('pending','active')""", cid=data.class_id).scalar_one()
    if group.capacity is not None and count >= group.capacity:
        raise HTTPException(409, "class_full")
    try:
        if isinstance(data.student, UUID):
            sid = get(ctx, """SELECT id FROM students WHERE id=:sid AND establishment_id=:e
                AND status='active' FOR UPDATE""", sid=data.student)["id"]
            last = run(ctx, """SELECT max(y.start_date) FROM enrollments e JOIN academic_years y
                ON e.academic_year_id=y.id WHERE e.student_id=:sid AND e.status!='cancelled'""", sid=sid).scalar()
            if not last or last >= group.start_date:
                raise HTTPException(409, "later_year_required")
            action = "reenrolled"
        else:
            sid = run(ctx, """INSERT INTO students(establishment_id,matricule,first_name,last_name,birth_date)
                VALUES (:e,next_matricule(:e,:year),:first_name,:last_name,:birth_date) RETURNING id""",
                year=group.start_date.year, **data.student.student.model_dump()).scalar_one()
            link_family(ctx, sid, data.student.guardians)
            action = "enrolled"
        run(ctx, """INSERT INTO enrollments(establishment_id,student_id,academic_year_id,class_id,status)
            VALUES (:e,:sid,:year,:cid,'active')""", sid=sid, year=group.id, cid=data.class_id)
        audit(ctx, action, sid, {"class_id": str(data.class_id)})
        return detail(sid, ctx)
    except IntegrityError:
        raise HTTPException(409, "registration_conflict") from None


@router.post("/school-years", status_code=201)
def prepare(data: Year, ctx: Ctx = Depends(require_roles("direction"))):
    get(ctx, "SELECT establishment_id FROM establishment_settings WHERE establishment_id=:e FOR UPDATE")
    current = get(ctx, """SELECT id,end_date FROM academic_years WHERE establishment_id=:e AND is_current""")
    if not 90 <= (data.end-data.start).days <= 366 or data.start <= current.end_date:
        raise HTTPException(422, "invalid_year")
    if run(ctx, "SELECT 1 FROM academic_years WHERE establishment_id=:e AND start_date>:end",
           end=current.end_date).first():
        raise HTTPException(409, "year_exists")
    label = f"{data.start.year}-{data.end.year}"
    year = run(ctx, """INSERT INTO academic_years(establishment_id,label,start_date,end_date)
        VALUES (:e,:label,:start,:end) RETURNING id""", label=label, **data.model_dump()).scalar_one()
    run(ctx, """INSERT INTO school_classes(establishment_id,academic_year_id,level_id,name,capacity,stream_id)
        SELECT :e,:year,level_id,name,capacity,stream_id FROM school_classes
        WHERE academic_year_id=:source AND status='active'""", year=year, source=current.id)
    audit(ctx, "year_prepared", year, {})
    return {"year": label}
