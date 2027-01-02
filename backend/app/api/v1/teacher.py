"""Espace enseignant. Une commande et sa preuve d'envoi dans la même transaction."""
import hashlib
import json
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field

from . import communications, results, teaching
from app.branding import identity
from .configuration import settings
from .school import Form, get, run
from .results import Teacher

router = APIRouter(prefix="/teacher", tags=["teacher"])


@router.get("/snapshot")
def snapshot(ctx: Teacher, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    school = get(ctx, "SELECT name,code FROM establishments WHERE id=:e")
    prefs = settings(ctx)
    assignments = run(ctx, results.LESSON + " AND t.user_id=:uid ORDER BY c.name,s.name",
                      **results.params(ctx)).mappings()
    lessons = []
    for a in assignments:
        periods = run(ctx, results.PERIOD + " ORDER BY p.sequence_no",
                      y=a.academic_year_id, k=a.cycle_id).mappings().all()
        slots = run(ctx, """SELECT b.id, b.day_of_week AS day, b.start_time AS start
            FROM timetable_slots b JOIN teaching_assignments a
            USING(teacher_id,class_id,subject_id,academic_year_id)
            WHERE a.id=:lid AND NOT b.archived ORDER BY day,start""",lid=a.id).mappings().all()
        pupils = run(ctx, """SELECT s.id,s.matricule,s.first_name||' '||s.last_name AS name
            FROM students s JOIN enrollments n ON n.student_id=s.id
            WHERE n.class_id=:c AND n.status='active' ORDER BY s.last_name,s.first_name,s.matricule""",
            c=a.class_id).mappings().all()
        lessons.append(dict(id=a.id, group=a.class_name, subject=a.subject, scale=a.scale,
                            mode=a.mode, periods=periods, slots=slots, pupils=pupils))
    return dict(account=ctx.user.id, school=school.name, code=school.code,
                name=ctx.user.username, lessons=lessons, brand=identity(prefs),
                homework="assignments" in prefs.get("modules",[]))


class Roll(Form):
    kind: Literal["roll"]
    slot: UUID
    day: date
    marks: list[teaching.Mark] = Field(min_length=1,max_length=1000)


class Grades(results.New):
    kind: Literal["grades"]


class Homework(Form):
    kind: Literal["homework"]
    title: str = Field(min_length=1,max_length=180)
    body: str = Field(min_length=1,max_length=3000)
    due: date


class Action(Form):
    id: UUID
    lesson: UUID
    payload: Roll | Grades | Homework = Field(discriminator="kind")


@router.post("/outbox")
def send(data: Action, ctx: Teacher):
    args = dict(u=ctx.user.id, a=data.id)
    fingerprint = hashlib.sha256(json.dumps(data.model_dump(mode="json"),sort_keys=True).encode()).hexdigest()
    inserted = run(ctx, """INSERT INTO mobile_actions VALUES (:u,:a,:f)
        ON CONFLICT DO NOTHING RETURNING action""", **args, f=fingerprint).scalar()
    if not inserted:
        if run(ctx,"SELECT fingerprint FROM mobile_actions WHERE parent=:u AND action=:a",
               **args).scalar() != fingerprint:
            raise HTTPException(409,"action_conflict")
        return {"status":"duplicate"}
    a = results.lesson(ctx, data.lesson)
    if a.user_id != ctx.user.id:
        raise HTTPException(403,"forbidden")
    item = data.payload
    fields = item.model_dump(exclude={"kind"})
    if isinstance(item, Roll):
        get(ctx, """SELECT b.id FROM timetable_slots b JOIN teaching_assignments t
            USING(teacher_id,class_id,subject_id,academic_year_id)
            WHERE t.id=:lid AND b.id=:slot AND NOT b.archived FOR SHARE OF b""",
            lid=a.id,slot=item.slot)
        if any(m.status=="excused" or m.decision or m.reason for m in item.marks):
            raise HTTPException(403,"forbidden")
        teaching.save_roll(teaching.Register(group=a.class_id, **fields),ctx,new_only=True)
    elif isinstance(item, Grades):
        if item.lesson != a.id:
            raise HTTPException(422,"invalid_result")
        results.create(results.New(**fields),ctx)
    else:
        communications.publish(communications.Post(kind="homework",lesson=a.id,group=a.class_id,**fields),ctx)
    return {"status":"saved"}
