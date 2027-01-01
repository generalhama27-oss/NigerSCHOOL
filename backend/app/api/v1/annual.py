from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field

from .school import Ctx, Form, require_roles, get, run, audit
from .results import (
    Reviewer,
    PERIOD,
    advance,
    Step,
    check,
    entries,
    lock,
    dict_to_sheet,
)
from .bulletin import issue_class, ranks, metadata, store_card

router = APIRouter(tags=["results"])
Director = Annotated[Ctx, Depends(require_roles("direction"))]


class Access(Form):
    cycles: list[UUID]


@router.get("/reviewers")
def reviewers(ctx: Director):
    cycles = (
        run(
            ctx,
            "SELECT id,name FROM cycles WHERE establishment_id=:e AND status='active' ORDER BY display_order",
        )
        .mappings()
        .all()
    )
    users = (
        run(
            ctx,
            """SELECT u.id,u.username,ARRAY(SELECT cycle_id FROM cycle_reviewers WHERE user_id=u.id) cycles
       FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id
       WHERE r.code='cycle_manager' AND u.establishment_id=:e ORDER BY u.username""",
        )
        .mappings()
        .all()
    )
    return dict(cycles=cycles, users=users)


@router.put("/reviewers/{uid}")
def grant(uid: UUID, data: Access, ctx: Director):
    get(
        ctx,
        """SELECT u.id FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id
       WHERE r.code='cycle_manager' AND u.establishment_id=:e AND u.id=:u FOR UPDATE OF u""",
        u=uid,
    )
    run(
        ctx,
        "DELETE FROM cycle_reviewers WHERE user_id=:u AND establishment_id=:e",
        u=uid,
    )
    for cycle in set(data.cycles):
        get(
            ctx,
            """INSERT INTO cycle_reviewers SELECT :e,:u,id FROM cycles WHERE id=:c AND establishment_id=:e
        AND status='active' RETURNING cycle_id""",
            u=uid,
            c=cycle,
        )
    audit(ctx, "reviewer_cycles", uid, data.model_dump(mode="json"))
    return {"ok": True}


def group(ctx, cid, writing=False):
    return get(
        ctx,
        """SELECT cc.class_id,cc.cycle_id,cc.academic_year_id,cc.assessment_mode,
        g.scale_max,g.rounding_decimals FROM class_cycle cc JOIN school_classes c ON c.id=cc.class_id
        JOIN academic_years y ON y.id=cc.academic_year_id LEFT JOIN grading_schemes g ON g.cycle_id=cc.cycle_id
        AND g.status='active' AND g.is_default WHERE c.id=:c AND c.establishment_id=:e AND y.is_current
        AND (:admin OR reviews_cycle(:u,cc.cycle_id)) FOR SHARE OF y"""
        + (" FOR UPDATE OF c" if writing else ""),
        c=cid,
        admin="direction" in ctx.roles,
        u=ctx.user.id,
    )


@router.post("/classes/{cid}/publish/{pid}")
def collective(cid: UUID, pid: UUID, ctx: Director):
    group(ctx, cid, True)
    pending = run(
        ctx,
        """SELECT b.id,b.stage FROM result_sheets b JOIN teaching_assignments a ON a.id=b.lesson
        WHERE a.class_id=:c AND b.period=:p AND b.stage<>'published' ORDER BY b.id FOR UPDATE OF b""",
        c=cid,
        p=pid,
    ).all()
    check(
        pending and all(r.stage == "validated" for r in pending),
        "validation_required",
        409,
    )
    students = set()
    for r in pending:
        sheet, a = lock(ctx, r.id)
        students.update(UUID(str(m["student"])) for m in entries(ctx, sheet))
        advance(r.id, Step(action="publish"), ctx, False)
    issue_class(ctx, dict_to_sheet(sheet, a), students)
    audit(ctx, "class_published", cid, {"sheets": len(pending), "period": str(pid)})
    return {"sheets": len(pending), "students": len(students)}


def summary(ctx, c):
    periods = (
        run(ctx, PERIOD + " ORDER BY p.sequence_no", y=c.academic_year_id, k=c.cycle_id)
        .mappings()
        .all()
    )
    roster = run(
        ctx,
        """SELECT s.id,s.first_name||' '||s.last_name AS name,s.matricule FROM students s
      JOIN enrollments n ON n.student_id=s.id WHERE n.class_id=:c AND n.status='active' ORDER BY s.last_name,s.first_name,s.matricule""",
        c=c.class_id,
    ).mappings()
    latest = defaultdict(dict)
    for r in run(
        ctx,
        """SELECT DISTINCT ON (student_id,academic_period_id) student_id,academic_period_id,id,general_average,
        class_rank,ranked_count,decision,version,source_cards FROM report_cards WHERE class_id=:c AND status='published'
        ORDER BY student_id,academic_period_id,version DESC""",
        c=c.class_id,
    ).mappings():
        latest[r.student_id][r.academic_period_id] = r
    rows = []
    numeric = c.assessment_mode == "numeric"
    for pupil in roster:
        cards = latest[pupil.id]
        parts = [cards.get(p.id) for p in periods]
        complete = bool(parts) and all(parts)
        total = None
        if complete and numeric and all(p.general_average is not None for p in parts):
            total = (sum(p.general_average for p in parts) / len(parts)).quantize(
                Decimal(1).scaleb(-c.rounding_decimals), rounding=ROUND_HALF_UP
            )
        sources = [p.id for p in parts if p]
        old = cards.get(None)
        rows.append(
            dict(
                **pupil,
                parts=parts,
                complete=complete,
                total=total,
                sources=sources,
                previous=old,
                changed=bool(old and old.source_cards != sources),
            )
        )
    ranks_by_id, count = ranks({r["id"]: r["total"] for r in rows})
    for r in rows:
        r["rank"] = ranks_by_id[r["id"]]
        old = r["previous"]
        if old and (old.class_rank != r["rank"] or old.ranked_count != count):
            r["changed"] = True
    return dict(
        periods=periods, students=rows, count=count, numeric=numeric, scale=c.scale_max
    )


@router.get("/classes/{cid}/annual")
def annual(cid: UUID, ctx: Reviewer):
    return summary(ctx, group(ctx, cid))


class Decision(Form):
    student: UUID
    decision: Literal["promote", "repeat", "defer"]
    sources: list[UUID]
    version: int = Field(ge=0)


class Council(Form):
    decisions: list[Decision] = Field(min_length=1, max_length=1000)


@router.post("/classes/{cid}/annual")
def publish_year(cid: UUID, data: Council, ctx: Director):
    c = group(ctx, cid, True)
    check(
        not run(
            ctx,
            """SELECT 1 FROM result_sheets b JOIN teaching_assignments a ON a.id=b.lesson
        WHERE a.class_id=:c AND b.stage<>'published' LIMIT 1""",
            c=cid,
        ).first(),
        "validation_required",
        409,
    )
    report = summary(ctx, c)
    pupils = {r["id"]: r for r in report["students"]}
    check(len({d.student for d in data.decisions}) == len(data.decisions))
    sheet = SimpleNamespace(
        class_id=cid,
        cycle_id=c.cycle_id,
        academic_year_id=c.academic_year_id,
        period=None,
    )
    ids = []
    for d in sorted(data.decisions, key=lambda d: d.student):
        r = pupils.get(d.student)
        check(
            r and r["complete"] and r["sources"] == d.sources, "annual_incomplete", 409
        )
        old = r["previous"]
        check(d.version == (old.version if old else 0), "annual_incomplete", 409)
        check(
            not old or r["changed"] or old.decision != d.decision,
            "record_conflict",
            409,
        )
        lines = []
        for p, part in zip(report["periods"], r["parts"]):
            items = (
                run(
                    ctx,
                    """SELECT label,average,level,appreciation FROM report_card_lines
                WHERE report_card_id=:id ORDER BY label""",
                    id=part.id,
                )
                .mappings()
                .all()
            )
            if report["numeric"]:
                details = "   •   ".join(
                    f"{v.label} · {v.average.normalize():f}"
                    if v.average is not None
                    else f"{v.label} · {v.appreciation}"
                    for v in items
                )
                lines.append(
                    dict(
                        label=p.name,
                        coefficient=1,
                        level=None,
                        average=part.general_average,
                        note=details,
                    )
                )
            else:
                lines.extend(
                    dict(
                        label=f"{p.name} · {v.label}",
                        level=v.level,
                        average=None,
                        coefficient=None,
                        note=v.appreciation,
                    )
                    for v in items
                )
        meta = metadata(ctx, sheet, d.student)
        card = store_card(
            ctx,
            sheet,
            d.student,
            meta,
            lines,
            r["total"],
            r["rank"],
            report["count"],
            d.decision,
            d.sources,
        )
        ids.append(card)
        audit(
            ctx,
            "council_decision",
            card,
            {"decision": d.decision, "student": str(d.student)},
        )
    return {"cards": ids}
