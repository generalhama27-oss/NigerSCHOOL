from datetime import date, time
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.exc import IntegrityError
from .school import Ctx, Form, run, get, require_roles, audit

router = APIRouter(prefix="/teaching", tags=["teaching"])
Manager = Annotated[Ctx, Depends(require_roles("direction"))]
Reader = Annotated[Ctx, Depends(require_roles("direction", "teacher", "supervisor"))]
Name = Annotated[str, Field(min_length=1, max_length=100)]
Number = Annotated[str, Field(min_length=1, max_length=40)]


def restricted(ctx):
    return not ctx.roles.intersection({"direction", "supervisor"})


def year(ctx, term=None, reading=False):
    if term and not ctx.roles.intersection({"direction", "supervisor"}):
        raise HTTPException(403, "forbidden")
    return get(
        ctx,
        """SELECT id,label,start_date,end_date,is_current,status FROM academic_years
        WHERE establishment_id=:e AND (CASE WHEN CAST(:term AS uuid) IS NULL THEN is_current ELSE id=:term END)
        AND (is_current OR status='archived' OR :admin) AND (:reading OR status='active') FOR SHARE""",
        term=term,
        reading=reading,
        admin="direction" in ctx.roles,
    )


def save(ctx, sql, **args):
    try:
        return get(ctx, sql, **args).id
    except IntegrityError as exc:
        raise HTTPException(
            409, "overlap" if exc.orig.sqlstate == "23P01" else "record_conflict"
        ) from None


@router.get("")
def overview(ctx: Reader, term: UUID | None = None):
    y = year(ctx, term, True)
    args = dict(
        y=y.id, admin="direction" in ctx.roles, limited=restricted(ctx), u=ctx.user.id
    )

    def rows(sql):
        return run(ctx, sql, **args).mappings().all()

    result = dict(
        year=y.id,
        current=y.is_current,
        archived=y.status == "archived",
        years=rows("""SELECT id,label,is_current,status FROM academic_years WHERE establishment_id=:e
          AND (is_current OR status='archived' OR :admin) ORDER BY start_date DESC""")
        if not restricted(ctx)
        else [],
        start=y.start_date,
        end=y.end_date,
        classes=rows("""SELECT id,name FROM school_classes WHERE academic_year_id=:y AND status='active'
    AND (NOT :limited OR teacher_teaches_class(:u,id)) ORDER BY name"""),
        lessons=rows("""SELECT a.id,a.class_id,a.teacher_id,a.subject_id,c.name AS class_name,s.name AS subject,
      coalesce(t.full_name,t.employee_number) AS teacher,cs.coefficient,cs.weekly_hours
      FROM teaching_assignments a JOIN teachers t ON t.id=a.teacher_id JOIN subjects s ON s.id=a.subject_id
      JOIN school_classes c ON c.id=a.class_id JOIN class_subjects cs ON cs.class_id=c.id AND cs.subject_id=s.id
      WHERE a.academic_year_id=:y AND a.status='active' AND t.status='active' AND s.status='active'
      AND (NOT :limited OR t.user_id=:u) ORDER BY c.name,s.name"""),
        slots=rows("""SELECT b.id,a.id AS lesson,b.day_of_week AS day,b.start_time AS start,b.end_time AS finish,r.name AS room
      FROM timetable_slots b JOIN teaching_assignments a USING(teacher_id,class_id,subject_id,academic_year_id)
      JOIN teachers t ON t.id=b.teacher_id LEFT JOIN rooms r ON r.id=b.room_id
      WHERE NOT b.archived AND b.academic_year_id=:y AND a.status='active' AND t.status='active'
      AND (NOT :limited OR t.user_id=:u) ORDER BY b.day_of_week,b.start_time"""),
    )
    if "direction" in ctx.roles:
        result["people"] = (
            rows("""SELECT t.id,'teacher' AS kind,t.employee_number AS number,t.full_name AS name,
        t.specialty AS title,t.hire_date,t.status,u.username FROM teachers t LEFT JOIN users u ON u.id=t.user_id
        WHERE t.establishment_id=:e UNION ALL SELECT t.id,'staff',t.employee_number,t.full_name,t.job_title,
        t.hire_date,t.status,u.username FROM staff t LEFT JOIN users u ON u.id=t.user_id WHERE t.establishment_id=:e ORDER BY number""")
        )
        result["subjects"] = rows(
            "SELECT id,code,name FROM subjects WHERE establishment_id=:e AND status='active' ORDER BY name"
        )
    return result


class Person(Form):
    id: UUID | None = None
    kind: Literal["teacher", "staff"]
    number: Number
    name: Name
    title: Name
    hire_date: date | None = None
    username: str | None = None


@router.post("/people")
def person(data: Person, ctx: Manager):
    teacher = data.kind == "teacher"
    table, column = ("teachers", "specialty") if teacher else ("staff", "job_title")
    user = None
    if data.username:
        user = get(
            ctx,
            """SELECT u.id FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id
         WHERE u.establishment_id=:e AND u.username=:name AND u.is_active AND
         ((:teacher AND r.code='teacher') OR (NOT :teacher AND r.code IN ('direction','secretariat','cycle_manager','supervisor','accountant')))""",
            name=data.username,
            teacher=teacher,
        ).id
    if data.id:
        get(
            ctx,
            f"SELECT id FROM {table} WHERE id=:id AND establishment_id=:e AND status='active' FOR UPDATE",
            id=data.id,
        )
        sql = f"""UPDATE {table} SET employee_number=:number,full_name=:name,{column}=:title,hire_date=:hire_date,user_id=:uid
        WHERE id=:id AND establishment_id=:e RETURNING id"""
    else:
        sql = f"""INSERT INTO {table}(establishment_id,employee_number,full_name,{column},hire_date,user_id)
        VALUES(:e,:number,:name,:title,:hire_date,:uid) RETURNING id"""
    pid = save(ctx, sql, uid=user, **data.model_dump())
    audit(ctx, "person_saved", pid, {"kind": data.kind})
    return {"id": pid}


class Subject(Form):
    id: UUID | None = None
    code: str = Field(min_length=1, max_length=30)
    name: Name


@router.post("/subjects")
def subject(data: Subject, ctx: Manager):
    sql = (
        "UPDATE subjects SET code=:code,name=:name WHERE id=:id AND establishment_id=:e RETURNING id"
        if data.id
        else "INSERT INTO subjects(establishment_id,code,name) VALUES(:e,:code,:name) RETURNING id"
    )
    sid = save(ctx, sql, **data.model_dump())
    audit(ctx, "subject_saved", sid, {})
    return {"id": sid}


class Lesson(Form):
    teacher: UUID
    group: UUID
    subject: UUID
    coefficient: float = Field(gt=0, le=999, allow_inf_nan=False)
    hours: float = Field(gt=0, le=168, allow_inf_nan=False)


@router.post("/lessons")
def assign(data: Lesson, ctx: Manager, term: UUID | None = None):
    args = data.model_dump() | dict(y=year(ctx, term).id)
    get(
        ctx,
        """SELECT c.id FROM school_classes c JOIN teachers t ON t.establishment_id=c.establishment_id
      JOIN subjects s ON s.establishment_id=c.establishment_id WHERE c.id=:group AND c.academic_year_id=:y
      AND t.id=:teacher AND s.id=:subject AND c.status='active' AND t.status='active' AND s.status='active'""",
        **args,
    )
    existing = run(
        ctx,
        """SELECT coefficient FROM class_subjects
        WHERE class_id=:group AND subject_id=:subject FOR UPDATE""",
        **args,
    ).scalar()
    if (
        existing is not None
        and float(existing) != data.coefficient
        and run(
            ctx,
            """SELECT 1 FROM result_sheets b JOIN teaching_assignments a ON a.id=b.lesson
        WHERE a.class_id=:group AND a.subject_id=:subject LIMIT 1""",
            **args,
        ).first()
    ):
        raise HTTPException(409, "coefficient_used")
    run(
        ctx,
        """INSERT INTO class_subjects(establishment_id,class_id,subject_id,coefficient,weekly_hours)
      VALUES(:e,:group,:subject,:coefficient,:hours) ON CONFLICT(class_id,subject_id)
      DO UPDATE SET coefficient=excluded.coefficient,weekly_hours=excluded.weekly_hours""",
        **args,
    )
    lid = save(
        ctx,
        """INSERT INTO teaching_assignments(establishment_id,teacher_id,class_id,subject_id,academic_year_id)
      VALUES(:e,:teacher,:group,:subject,:y) ON CONFLICT(teacher_id,class_id,subject_id,academic_year_id)
      DO UPDATE SET status='active' RETURNING id""",
        **args,
    )
    audit(ctx, "lesson_saved", lid, {})
    return {"id": lid}


@router.delete("/lessons/{lid}")
def retire(lid: UUID, ctx: Manager, term: UUID | None = None):
    a = get(
        ctx,
        "SELECT * FROM teaching_assignments WHERE id=:l AND academic_year_id=:y FOR UPDATE",
        l=lid,
        y=year(ctx, term).id,
    )
    if run(
        ctx,
        "SELECT 1 FROM timetable_slots WHERE NOT archived AND teacher_id=:t AND class_id=:c AND subject_id=:s",
        t=a.teacher_id,
        c=a.class_id,
        s=a.subject_id,
    ).first():
        raise HTTPException(409, "record_conflict")
    run(ctx, "UPDATE teaching_assignments SET status='inactive' WHERE id=:l", l=lid)
    audit(ctx, "lesson_removed", lid, {})
    return {"ok": True}


class Slot(Form):
    lesson: UUID
    day: int = Field(ge=1, le=7)
    start: time
    finish: time
    room: str = Field(min_length=1, max_length=80)


@router.post("/slots")
def schedule(data: Slot, ctx: Manager, term: UUID | None = None):
    if data.start.tzinfo or data.finish.tzinfo or data.start >= data.finish:
        raise HTTPException(422, "invalid_time")
    args = data.model_dump() | dict(y=year(ctx, term).id)
    get(
        ctx,
        "SELECT a.id FROM teaching_assignments a JOIN teachers t ON t.id=a.teacher_id WHERE a.id=:lesson AND a.academic_year_id=:y AND a.status='active' AND t.status='active' FOR SHARE",
        **args,
    )
    room = save(
        ctx,
        """INSERT INTO rooms(establishment_id,name) VALUES(:e,:name)
      ON CONFLICT(establishment_id,name) DO UPDATE SET name=excluded.name RETURNING id""",
        name=" ".join(data.room.upper().split()),
    )
    sid = save(
        ctx,
        """INSERT INTO timetable_slots(establishment_id,teacher_id,class_id,subject_id,academic_year_id,day_of_week,start_time,end_time,room_id)
       SELECT :e,teacher_id,class_id,subject_id,:y,:day,:start,:finish,:rid FROM teaching_assignments WHERE id=:lesson RETURNING id""",
        rid=room,
        **args,
    )
    audit(ctx, "slot_created", sid, {})
    return {"id": sid}


@router.delete("/slots/{sid}")
def remove(sid: UUID, ctx: Manager, term: UUID | None = None):
    save(
        ctx,
        "UPDATE timetable_slots SET archived=true WHERE NOT archived AND id=:s AND academic_year_id=:y RETURNING id",
        s=sid,
        y=year(ctx, term).id,
    )
    audit(ctx, "slot_removed", sid, {})
    return {"ok": True}


def scope(ctx, group, day, slot):
    y = year(ctx)
    args = dict(
        c=group,
        d=day,
        s=slot,
        p=str(slot) if slot else "journee",
        u=ctx.user.id,
        limited=restricted(ctx),
        y=y.id,
    )
    get(
        ctx,
        """SELECT id FROM school_classes WHERE id=:c AND academic_year_id=:y AND status='active'
        AND (NOT :limited OR teacher_teaches_class(:u,id))""",
        **args,
    )
    if not y.start_date <= day <= y.end_date:
        raise HTTPException(422, "invalid_day")
    if slot:
        get(
            ctx,
            """SELECT b.id FROM timetable_slots b JOIN teachers t ON t.id=b.teacher_id
            WHERE NOT b.archived AND b.id=:s AND b.class_id=:c AND b.day_of_week=extract(isodow FROM CAST(:d AS date))
            AND (NOT :limited OR t.user_id=:u) FOR SHARE OF b""",
            **args,
        )
    elif restricted(ctx):
        raise HTTPException(403, "forbidden")
    return args


@router.get("/roll")
def roll(group: UUID, day: date, ctx: Reader, slot: UUID | None = None):
    return (
        run(
            ctx,
            """SELECT r.id AS record_id,s.id,s.matricule,s.first_name,s.last_name,r.status,r.minutes_late AS minutes,
      r.justification AS reason,r.justification_status AS decision FROM enrollments e JOIN students s ON s.id=e.student_id
      LEFT JOIN attendance_records r ON r.student_id=s.id AND r.class_id=e.class_id AND r.attendance_date=:d AND r.period_label=:p
      WHERE e.class_id=:c AND e.status='active' ORDER BY s.last_name,s.first_name,s.matricule""",
            **scope(ctx, group, day, slot),
        )
        .mappings()
        .all()
    )


class Mark(Form):
    id: UUID
    status: Literal["present", "absent", "late", "excused"]
    minutes: int | None = Field(None, ge=1, le=720)
    reason: str | None = Field(None, max_length=500)
    decision: Literal["pending", "accepted", "rejected"] | None = None


class Register(Form):
    group: UUID
    day: date
    slot: UUID | None = None
    marks: list[Mark] = Field(min_length=1, max_length=1000)


@router.post("/roll")
def record(data: Register, ctx: Reader):
    return save_roll(data, ctx)


def save_roll(data: Register, ctx, new_only=False):
    args = scope(ctx, data.group, data.day, data.slot)
    if run(
        ctx,
        "SELECT CAST(:d AS date) > (now() AT TIME ZONE 'Africa/Niamey')::date",
        **args,
    ).scalar():
        raise HTTPException(422, "invalid_day")
    ids = {m.id for m in data.marks}
    if len(ids) != len(data.marks):
        raise HTTPException(422, "invalid_mark")
    for m in data.marks:
        if (
            (m.status == "late") != (m.minutes is not None)
            or (m.status == "excused" and not m.reason)
            or (m.decision and not m.reason)
            or (m.status == "present" and m.reason)
        ):
            raise HTTPException(422, "invalid_mark")
        if restricted(ctx) and (
            m.status == "excused" or m.decision in ("accepted", "rejected")
        ):
            raise HTTPException(403, "forbidden")
        decision = (
            ("accepted" if m.status == "excused" else m.decision or "pending")
            if m.reason
            else None
        )
        get(
            ctx,
            "SELECT id FROM enrollments WHERE student_id=:id AND class_id=:c AND status='active' FOR SHARE",
            id=m.id,
            **args,
        )
        saved = run(
            ctx,
            """INSERT INTO attendance_records(establishment_id,student_id,class_id,recorded_by,attendance_date,
          period_label,slot_id,status,minutes_late,justification,justification_status,justified_at)
          VALUES(:e,:id,:c,:u,:d,:p,:s,:status,:minutes,:reason,CAST(:decision AS text),CASE WHEN CAST(:decision AS text) IN ('accepted','rejected') THEN now() END)
          ON CONFLICT(student_id,attendance_date,period_label) DO UPDATE SET status=excluded.status,minutes_late=excluded.minutes_late,
          recorded_by=:u,justification=excluded.justification,justification_status=excluded.justification_status,justified_at=excluded.justified_at
          WHERE NOT :new_only AND attendance_records.class_id=:c AND (NOT :limited OR coalesce(attendance_records.justification_status,'pending')='pending')
          RETURNING id""",
            **args,
            **m.model_dump(exclude={"decision"}),
            new_only=new_only,
            decision=decision,
        ).scalar()
        if not saved:
            raise HTTPException(409, "record_conflict")
    audit(
        ctx,
        "roll_saved",
        data.group,
        {"day": str(data.day), "period": args["p"], "count": len(ids)},
    )
    return {"count": len(ids)}


@router.get("/history")
def history(
    group: UUID, ctx: Annotated[Ctx, Depends(require_roles("direction", "supervisor"))]
):
    get(
        ctx,
        "SELECT id FROM school_classes WHERE establishment_id=:e AND id=:c",
        c=group,
    )
    return (
        run(
            ctx,
            """SELECT s.id,s.first_name,s.last_name,s.matricule,r.slot_id IS NULL AS daily,
        count(*) FILTER(WHERE r.status='present') AS present,
        count(*) FILTER(WHERE r.status='absent') AS absent,
        count(*) FILTER(WHERE r.status='late') AS late,
        count(*) FILTER(WHERE r.status='excused') AS excused,
        coalesce(sum(r.minutes_late),0) AS minutes,
        json_agg(json_build_object('record_id',r.id,'date',r.attendance_date,'status',r.status,'time',b.start_time,
            'subject',m.name,'minutes',r.minutes_late,'reason',r.justification,'decision',r.justification_status)
            ORDER BY r.attendance_date DESC,b.start_time) AS events
        FROM attendance_records r JOIN students s ON s.id=r.student_id
        LEFT JOIN timetable_slots b ON b.id=r.slot_id LEFT JOIN subjects m ON m.id=b.subject_id
        WHERE r.class_id=:c AND r.establishment_id=:e
        GROUP BY s.id,r.slot_id IS NULL ORDER BY s.last_name,s.first_name,s.matricule,daily DESC""",
            c=group,
        )
        .mappings()
        .all()
    )


class StaffStatus(Form):
    kind: Literal["staff", "teacher"]
    status: Literal["active", "inactive", "archived"]


@router.put("/people/{pid}/status")
def change_status(pid: UUID, data: StaffStatus, ctx: Manager):
    table = "teachers" if data.kind == "teacher" else "staff"
    row = get(
        ctx,
        f"SELECT status,user_id FROM {table} WHERE id=:id AND establishment_id=:e FOR UPDATE",
        id=pid,
    )
    if row.user_id == ctx.user.id and data.status != "active":
        raise HTTPException(409, "own_status")
    if (
        data.kind == "teacher"
        and data.status != "active"
        and run(
            ctx,
            """SELECT 1 FROM timetable_slots b JOIN academic_years y ON y.id=b.academic_year_id
        WHERE b.teacher_id=:id AND NOT b.archived AND y.status='active' LIMIT 1""",
            id=pid,
        ).first()
    ):
        raise HTTPException(409, "teacher_scheduled")
    run(
        ctx,
        f"UPDATE {table} SET status=:status WHERE id=:id AND establishment_id=:e",
        id=pid,
        status=data.status,
    )
    if row.user_id and data.status != "active":
        run(
            ctx,
            "UPDATE refresh_tokens SET revoked_at=now() WHERE user_id=:u AND revoked_at IS NULL",
            u=row.user_id,
        )
    audit(
        ctx,
        "staff_status",
        pid,
        {"kind": data.kind, "before": row.status, "after": data.status},
    )
    return {"status": data.status}
