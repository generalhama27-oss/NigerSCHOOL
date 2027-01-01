import json
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy.exc import IntegrityError

from .school import Form, Ctx, get, run, audit, require_roles
from .bulletin import issue_class

router = APIRouter(tags=["results"])
Staff = Annotated[Ctx, Depends(require_roles("teacher", "cycle_manager", "direction"))]
Teacher = Annotated[Ctx, Depends(require_roles("teacher"))]
Parent = Annotated[Ctx, Depends(require_roles("parent"))]
Reviewer = Annotated[Ctx, Depends(require_roles("direction", "cycle_manager"))]
Weight = Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2)]


class Mark(Form):
    exception: Literal["absent", "exempt"] | None = None
    student: UUID
    score: Decimal | None = Field(None, ge=0, max_digits=6, decimal_places=2)
    level: Literal["acquired", "in_progress", "not_acquired"] | None = None
    note: str | None = Field(None, max_length=500)


class Batch(Form):
    marks: list[Mark] = Field(min_length=1, max_length=500)
    reason: str | None = Field(None, min_length=3, max_length=60)


class New(Batch):
    lesson: UUID
    period: UUID
    title: str = Field(min_length=1, max_length=180)
    day: date
    maximum: Weight | None = None
    coefficient: Weight | None = None
    domain: str | None = Field(None, min_length=1, max_length=120)


class Step(Form):
    action: Literal["submit", "validate", "return", "publish"]
    feedback: str | None = Field(None, min_length=3, max_length=300)


def check(ok, code="invalid_result", status=422):
    if not ok:
        raise HTTPException(status, code)


def params(ctx):
    return dict(uid=ctx.user.id, manager="direction" in ctx.roles)


LESSON = """SELECT a.id,a.class_id,a.academic_year_id,t.user_id,c.name AS class_name,s.name AS subject,
    coalesce(t.full_name,t.employee_number) AS teacher,cc.cycle_id,cc.assessment_mode AS mode,cs.coefficient,g.id AS scheme,
    g.scale_max AS scale,g.calculation_method AS method
    FROM teaching_assignments a JOIN class_cycle cc ON cc.class_id=a.class_id
    JOIN academic_years y ON y.id=a.academic_year_id JOIN school_classes c ON c.id=a.class_id
    JOIN teachers t ON t.id=a.teacher_id JOIN subjects s ON s.id=a.subject_id
    JOIN class_subjects cs ON cs.subject_id=a.subject_id AND cs.class_id=a.class_id
    LEFT JOIN grading_schemes g ON g.cycle_id=cc.cycle_id AND g.is_default AND g.status='active'
    WHERE a.establishment_id=:e AND y.is_current AND a.status='active' AND t.status='active'
    AND c.status='active' AND s.status='active' AND (:manager OR reviews_cycle(:uid,cc.cycle_id) OR t.user_id=:uid)"""
PERIOD = """SELECT p.id,p.name,p.start_date,p.end_date,p.is_locked FROM academic_periods p
    WHERE p.academic_year_id=:y AND (p.cycle_id=:k OR (p.cycle_id IS NULL AND NOT EXISTS
    (SELECT 1 FROM academic_periods q WHERE q.academic_year_id=:y AND q.cycle_id=:k)))"""
SHEET = """SELECT b.*,coalesce(e.title,k.label) title,e.max_score AS maximum,e.coefficient,d.name AS domain
    FROM result_sheets b LEFT JOIN evaluations e ON e.id=b.evaluation
    LEFT JOIN competencies k ON k.id=b.skill LEFT JOIN competency_domains d ON d.id=k.domain_id"""


@router.get("/results")
def lessons(ctx: Staff):
    return run(ctx, LESSON + " ORDER BY c.name,s.name", **params(ctx)).mappings().all()


def lesson(ctx, lid):
    return get(
        ctx, LESSON + " AND a.id=:id FOR SHARE OF a,y,t,cs", id=lid, **params(ctx)
    )


def entries(ctx, row):
    if row.proposal:
        return row.proposal
    if row.skill:
        sql = "SELECT student_id student,level,exception,observation note FROM competency_assessments WHERE sheet_id=:id"
    else:
        sql = "SELECT student_id student,score,exception,comment note FROM grades WHERE evaluation_id=:id"
    return run(ctx, sql, id=row.evaluation or row.id).mappings().all()


@router.get("/results/{lid}")
def board(lid: UUID, ctx: Staff):
    a = lesson(ctx, lid)
    periods = (
        run(ctx, PERIOD + " ORDER BY p.sequence_no", y=a.academic_year_id, k=a.cycle_id)
        .mappings()
        .all()
    )
    roster = (
        run(
            ctx,
            """SELECT s.id,s.matricule,s.first_name||' '||s.last_name AS name
      FROM students s JOIN enrollments n ON n.student_id=s.id WHERE n.class_id=:c AND n.status='active'
      ORDER BY s.last_name,s.first_name,s.matricule""",
            c=a.class_id,
        )
        .mappings()
        .all()
    )
    rows = (
        run(ctx, SHEET + " WHERE b.lesson=:id ORDER BY b.assessed_on DESC,b.id", id=lid)
        .mappings()
        .all()
    )
    return dict(
        periods=periods,
        students=roster,
        sheets=[dict(**r, marks=entries(ctx, r)) for r in rows],
    )


def unlocked(ctx, a, pid):
    period = get(
        ctx,
        PERIOD + " AND p.id=:p FOR SHARE",
        y=a.academic_year_id,
        k=a.cycle_id,
        p=pid,
    )
    check(not period.is_locked, "period_locked", 409)
    return period


def lock(ctx, sid):
    row = get(
        ctx, SHEET + " WHERE b.id=:id AND b.establishment_id=:e FOR UPDATE OF b", id=sid
    )
    a = lesson(ctx, row.lesson)
    unlocked(ctx, a, row.period)
    return row, a


def save_marks(ctx, row, a, data):
    ids = {m.student for m in data.marks}
    check(len(ids) == len(data.marks))
    correction = row.stage == "published" or row.proposal is not None
    if correction:
        check(
            data.reason and ids == {UUID(str(m["student"])) for m in entries(ctx, row)}
        )
    for m in data.marks:
        get(
            ctx,
            "SELECT id FROM enrollments WHERE class_id=:c AND student_id=:s AND status='active' FOR SHARE",
            c=a.class_id,
            s=m.student,
        )
        if m.exception:
            check(m.score is None and m.level is None)
        elif row.skill:
            check(m.level and m.score is None)
        else:
            check(
                m.level is None and m.score is not None and m.score <= row.maximum,
                "score_range",
            )
    if correction:
        run(
            ctx,
            """UPDATE result_sheets SET proposal=CAST(:marks AS jsonb),reason=:reason,stage='draft',reviewer=NULL WHERE id=:id""",
            id=row.id,
            reason=data.reason,
            marks=json.dumps([m.model_dump(mode="json") for m in data.marks]),
        )
    else:
        table, where, target = result_table(row)
        run(ctx, f"DELETE FROM {table} WHERE {where}=:id AND status='draft'", id=target)
        for m in data.marks:
            if row.skill:
                run(
                    ctx,
                    """INSERT INTO competency_assessments(establishment_id,student_id,competency_id,academic_period_id,class_id,level,exception,observation,entered_by,sheet_id)
                  VALUES(:e,:s,:skill,:p,:c,:level,:ex,:note,:u,:b)""",
                    s=m.student,
                    skill=row.skill,
                    p=row.period,
                    c=a.class_id,
                    level=m.level,
                    ex=m.exception,
                    note=m.note,
                    u=ctx.user.id,
                    b=row.id,
                )
            else:
                run(
                    ctx,
                    """INSERT INTO grades(establishment_id,student_id,evaluation_id,score,exception,comment,entered_by)
                  VALUES(:e,:s,:id,:score,:ex,:note,:u)""",
                    s=m.student,
                    id=row.evaluation,
                    score=m.score,
                    ex=m.exception,
                    note=m.note,
                    u=ctx.user.id,
                )
    audit(ctx, "results_saved", row.id, {"count": len(ids), "reason": data.reason})
    return {"id": row.id}


def result_table(row):
    return (
        ("competency_assessments", "sheet_id", row.id)
        if row.skill
        else ("grades", "evaluation_id", row.evaluation)
    )


@router.post("/results")
def create(data: New, ctx: Teacher):
    get(
        ctx,
        "SELECT establishment_id FROM establishment_settings WHERE establishment_id=:e FOR SHARE",
    )
    a = lesson(ctx, data.lesson)
    check(a.user_id == ctx.user.id, "forbidden", 403)
    p = unlocked(ctx, a, data.period)
    check(p.start_date <= data.day <= p.end_date)
    skill = evaluation = None
    try:
        if a.mode == "competency":
            check(data.domain and not data.maximum and not data.coefficient)
            domain = run(
                ctx,
                """INSERT INTO competency_domains(establishment_id,cycle_id,name) VALUES(:e,:k,:domain)
             ON CONFLICT(cycle_id,name) DO UPDATE SET name=excluded.name RETURNING id""",
                k=a.cycle_id,
                domain=data.domain,
            ).scalar_one()
            skill = run(
                ctx,
                """INSERT INTO competencies(establishment_id,domain_id,label) VALUES(:e,:d,:label)
              ON CONFLICT(domain_id,label) DO UPDATE SET label=excluded.label RETURNING id""",
                d=domain,
                label=data.title,
            ).scalar_one()
        else:
            check(data.maximum and data.coefficient and not data.domain and a.scheme)
            evaluation = run(
                ctx,
                """INSERT INTO evaluations(establishment_id,teaching_assignment_id,academic_period_id,grading_scheme_id,
              title,evaluation_date,max_score,coefficient) VALUES(:e,:l,:p,:g,:t,:day,:m,:w) RETURNING id""",
                l=a.id,
                p=p.id,
                g=a.scheme,
                t=data.title,
                day=data.day,
                m=data.maximum,
                w=data.coefficient,
            ).scalar_one()
        sid = run(
            ctx,
            """INSERT INTO result_sheets(establishment_id,lesson,period,evaluation,skill,assessed_on,author)
          VALUES(:e,:l,:p,:v,:k,:day,:u) RETURNING id""",
            l=a.id,
            p=p.id,
            v=evaluation,
            k=skill,
            day=data.day,
            u=ctx.user.id,
        ).scalar_one()
        return save_marks(ctx, get(ctx, SHEET + " WHERE b.id=:id", id=sid), a, data)
    except IntegrityError:
        raise HTTPException(409, "record_conflict") from None


@router.put("/results/{sid}")
def edit(sid: UUID, data: Batch, ctx: Teacher):
    row, a = lock(ctx, sid)
    check(
        row.author == ctx.user.id == a.user_id and row.stage in ("draft", "published"),
        "result_state",
        409,
    )
    try:
        return save_marks(ctx, row, a, data)
    except IntegrityError:
        raise HTTPException(409, "record_conflict") from None


@router.post("/results/{sid}/step")
def transition(sid: UUID, data: Step, ctx: Staff):
    return advance(sid, data, ctx, True)


def advance(sid, data, ctx, generate):
    row, a = lock(ctx, sid)
    role, before, after = {
        "submit": ("teacher", "draft", "submitted"),
        "validate": ("cycle_manager", "submitted", "validated"),
        "return": ("cycle_manager", "submitted", "draft"),
        "publish": ("direction", "validated", "published"),
    }[data.action]
    uid = ctx.user.id
    check(role in ctx.roles, "forbidden", 403)
    if role == "cycle_manager":
        check(
            run(ctx, "SELECT reviews_cycle(:u,:c)", u=uid, c=a.cycle_id).scalar(),
            "forbidden",
            403,
        )
    check(row.stage == before, "result_state", 409)
    check(
        (uid == row.author == a.user_id)
        if role == "teacher"
        else uid != row.author and uid != row.reviewer,
        "forbidden",
        403,
    )
    check(data.action != "return" or data.feedback)
    marks = entries(ctx, row)
    for m in marks:
        get(
            ctx,
            "SELECT id FROM enrollments WHERE class_id=:c AND student_id=:s AND status='active' FOR SHARE",
            c=a.class_id,
            s=m["student"],
        )
    table, where, target = result_table(row)
    if row.proposal is None:
        extra = (
            ",validated_by=:uid,validated_at=now()"
            if after == "validated" and row.evaluation
            else ""
        )
        run(
            ctx,
            f"UPDATE {table} SET status=:stage{extra} WHERE {where}=:id",
            stage=after,
            id=target,
            uid=uid,
        )
    elif after == "published":
        run(ctx, "SELECT set_config('app.correction_reason',:why,true)", why=row.reason)
        for v in row.proposal:
            m = Mark(**v)
            if row.skill:
                run(
                    ctx,
                    "UPDATE competency_assessments SET level=:l,exception=:ex,observation=:n WHERE sheet_id=:id AND student_id=:s",
                    l=m.level,
                    ex=m.exception,
                    n=m.note,
                    id=row.id,
                    s=m.student,
                )
            else:
                run(
                    ctx,
                    "UPDATE grades SET score=:v,exception=:ex,comment=:n,validated_by=:u,validated_at=now(),updated_at=now() WHERE evaluation_id=:id AND student_id=:s",
                    v=m.score,
                    ex=m.exception,
                    n=m.note,
                    u=row.reviewer,
                    id=row.evaluation,
                    s=m.student,
                )
        run(ctx, "SELECT set_config('app.correction_reason','',true)")
    if after == "published":
        check(
            row.skill or a.method in ("simple_average", "weighted_average"),
            "unsupported_method",
            409,
        )
        if row.evaluation:
            run(
                ctx,
                "UPDATE evaluations SET status='published' WHERE id=:id",
                id=row.evaluation,
            )
        if generate:
            issue_class(
                ctx, dict_to_sheet(row, a), {UUID(str(m["student"])) for m in marks}
            )
    run(
        ctx,
        """UPDATE result_sheets SET stage=:stage,reviewer=:review,feedback=:feedback,
      proposal=CASE WHEN :published THEN NULL ELSE proposal END WHERE id=:id""",
        stage=after,
        review=uid if after == "validated" else row.reviewer,
        feedback=data.feedback,
        published=after == "published",
        id=row.id,
    )
    audit(
        ctx,
        "results_" + data.action,
        row.id,
        {"reason": row.reason, "feedback": data.feedback},
    )
    return {"stage": after}


def dict_to_sheet(row, a):
    from types import SimpleNamespace

    return SimpleNamespace(
        skill=row.skill,
        period=row.period,
        class_id=a.class_id,
        academic_year_id=a.academic_year_id,
        cycle_id=a.cycle_id,
    )


@router.get("/report-cards")
def cards(ctx: Reviewer):
    return (
        run(
            ctx,
            """SELECT id,student_id,academic_period_id,version,class_id,general_average,class_rank,ranked_count,decision FROM report_cards
      WHERE establishment_id=:e AND status='published' AND (:manager OR reviews_cycle(:uid,(SELECT cycle_id FROM class_cycle cc WHERE cc.class_id=report_cards.class_id))) ORDER BY version DESC""",
            **params(ctx),
        )
        .mappings()
        .all()
    )


def pdf(content):
    check(content, "not_found", 404)
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": "attachment",
        },
    )


@router.get("/report-cards/{rid}.pdf")
def download(rid: UUID, ctx: Reviewer):
    return pdf(
        get(
            ctx,
            "SELECT pdf_data FROM report_cards WHERE id=:id AND establishment_id=:e AND status='published' AND (:manager OR reviews_cycle(:uid,(SELECT cycle_id FROM class_cycle cc WHERE cc.class_id=report_cards.class_id)))",
            id=rid,
            **params(ctx),
        ).pdf_data
    )


@router.get("/family/reports")
def family_reports(ctx: Parent):
    return run(ctx, "SELECT * FROM family_cards()").mappings().all()


@router.get("/family/reports/{rid}.pdf")
def family_download(rid: UUID, ctx: Parent):
    return pdf(run(ctx, "SELECT family_pdf(:id)", id=rid).scalar())
