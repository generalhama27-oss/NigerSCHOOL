"""Vie scolaire et indicateurs agrégés."""
import csv
from datetime import date, datetime
from io import BytesIO, StringIO
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response
from openpyxl import Workbook
from pydantic import Field

from app.deps import Ctx, require_roles
from .configuration import module_status, run, settings
from .portal import audit, need
from .school import Form, get

router = APIRouter(tags=["oversight"])
NIAMEY = ZoneInfo("Africa/Niamey")


def discipline(ctx: Ctx = Depends(require_roles("direction", "supervisor"))):
    module_status("discipline", ctx)
    return ctx


Officer = Annotated[Ctx, Depends(discipline)]
Analyst = Annotated[Ctx, Depends(need("statistics"))]


class Incident(Form):
    student: UUID
    day: date
    category: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=3, max_length=2000)


class Closure(Form):
    action: str = Field(min_length=3, max_length=1000)


@router.get("/discipline")
def cases(ctx: Officer, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    students = run(ctx, """SELECT DISTINCT s.id,s.first_name,s.last_name,s.matricule
        FROM students s JOIN enrollments n ON n.student_id=s.id
        JOIN academic_years y ON y.id=n.academic_year_id
        WHERE s.establishment_id=:e AND n.status='active' AND y.is_current
        ORDER BY s.last_name,s.first_name""").mappings().all()
    rows = run(ctx, """SELECT d.id,d.category,d.description,d.action_taken,d.closed_at,
        (d.incident_at AT TIME ZONE 'Africa/Niamey')::date AS day,
        s.matricule,s.first_name,s.last_name FROM disciplinary_records d
        JOIN students s ON s.id=d.student_id AND s.establishment_id=d.establishment_id
        WHERE d.establishment_id=:e ORDER BY d.closed_at IS NOT NULL,d.incident_at DESC""").mappings().all()
    audit(ctx, "discipline_viewed", ctx.user.id, {"count": len(rows)})
    return dict(students=students, rows=rows)


@router.post("/discipline", status_code=201)
def report(data: Incident, ctx: Officer):
    if data.day > datetime.now(NIAMEY).date():
        raise HTTPException(422, "future_incident")
    get(ctx, """SELECT n.id FROM enrollments n JOIN academic_years y ON y.id=n.academic_year_id
        WHERE n.establishment_id=:e AND n.student_id=:s AND n.status='active'
        AND y.is_current AND :day BETWEEN y.start_date AND y.end_date FOR SHARE""",
        s=data.student, day=data.day)
    key = run(ctx, """INSERT INTO disciplinary_records
        (establishment_id,student_id,incident_at,category,description,created_by)
        VALUES(:e,:s,:day,:category,:description,:u) RETURNING id""",
        s=data.student, day=datetime.combine(data.day, datetime.min.time(), NIAMEY),
        category=data.category, description=data.description, u=ctx.user.id).scalar_one()
    audit(ctx, "discipline_reported", key, {})
    return {"id": key}


@router.post("/discipline/{item}/close")
def close(item: UUID, data: Closure, ctx: Officer):
    get(ctx, """SELECT id FROM disciplinary_records WHERE id=:i AND establishment_id=:e""", i=item)
    if not run(ctx, """UPDATE disciplinary_records SET action_taken=:a,closed_by=:u,closed_at=now()
        WHERE id=:i AND establishment_id=:e AND closed_at IS NULL RETURNING id""",
        i=item, a=data.action, u=ctx.user.id).scalar():
        raise HTTPException(409, "already_closed")
    audit(ctx, "discipline_closed", item, {})
    return {"ok": True}


SUMMARY = """
WITH groups AS (
 SELECT c.id,c.name AS class_name,l.name AS level,cy.name AS cycle,y.label AS year
 FROM school_classes c JOIN levels l ON l.id=c.level_id JOIN cycles cy ON cy.id=l.cycle_id
 JOIN academic_years y ON y.id=c.academic_year_id
 WHERE c.establishment_id=:e AND y.id=:year
 AND (:all_cycles OR reviews_cycle(:uid,cy.id))
), totals AS (
 SELECT class_id,count(*) AS pupils FROM enrollments
 WHERE establishment_id=:e AND academic_year_id=:year AND status IN ('active','completed')
 GROUP BY class_id
), rolls AS (
 SELECT class_id,count(*) AS calls,count(*) FILTER(WHERE status='absent') AS absent,
 count(*) FILTER(WHERE status='late') AS late,
 round(100.0*count(*) FILTER(WHERE status IN ('present','late'))/count(*),2) AS attendance
 FROM attendance_records WHERE establishment_id=:e GROUP BY class_id
), latest AS (
 SELECT DISTINCT ON (student_id, academic_period_id) class_id,grading_scheme_id,general_average
 FROM report_cards WHERE establishment_id=:e AND academic_year_id=:year
 AND status='published' AND academic_period_id IS NOT NULL
 ORDER BY student_id,academic_period_id,version DESC
), grades AS (
 SELECT r.class_id,count(*) AS cards,round(avg(r.general_average*100/g.scale_max),2) AS mean_pct
 FROM latest r JOIN grading_schemes g ON g.id=r.grading_scheme_id GROUP BY r.class_id
)
SELECT groups.*,coalesce(pupils,0) AS pupils,coalesce(calls,0) AS calls,
 coalesce(absent,0) AS absent,coalesce(late,0) AS late,attendance,
 coalesce(cards,0) AS cards,mean_pct FROM groups
 LEFT JOIN totals ON totals.class_id=groups.id LEFT JOIN rolls ON rolls.class_id=groups.id
 LEFT JOIN grades ON grades.class_id=groups.id ORDER BY cycle,level,class_name
"""

LABELS = dict(year="Année", cycle="Cycle", level="Niveau", class_name="Classe",
              pupils="Inscrits", calls="Relevés", absent="Absences", late="Retards",
              attendance="Présence (%)", cards="Bulletins périodiques", mean_pct="Moyenne (%)")
MONEY = dict(billed="Facturé (XOF)", paid="Encaissé (XOF)", balance="Solde (XOF)")


@router.get("/statistics")
def statistics(ctx: Analyst, response: Response, year: UUID | None = None,
               export: Literal["csv", "xlsx"] | None = None):
    response.headers["Cache-Control"] = "private, no-store"
    years = run(ctx, """SELECT id,label FROM academic_years WHERE establishment_id=:e
        ORDER BY is_current DESC,start_date DESC""").mappings().all()
    if not years or year and year not in {r.id for r in years}:
        raise HTTPException(404, "not_found")
    year = year or years[0].id
    rows = run(ctx, SUMMARY, year=year, uid=ctx.user.id,
               all_cycles="cycle_manager" not in ctx.roles or "direction" in ctx.roles).mappings().all()
    money = None
    if "direction" in ctx.roles and "finance" in settings(ctx).get("modules", []):
        money = run(ctx, """SELECT billed,paid,billed-paid AS balance FROM (
          SELECT coalesce(sum(i.total_amount),0) AS billed,coalesce(sum(p.amount),0) AS paid
          FROM invoices i LEFT JOIN (SELECT invoice_id,sum(amount) AS amount FROM payments
            WHERE establishment_id=:e AND status='confirmed' GROUP BY invoice_id) p ON p.invoice_id=i.id
          WHERE i.establishment_id=:e AND i.academic_year_id=:year AND i.currency='XOF'
          AND i.status NOT IN ('draft','cancelled')) q""", year=year).mappings().one()
    if not export:
        return dict(years=years, year=year, rows=rows, money=money)
    audit(ctx, "statistics_exported", year, {"format": export, "classes": len(rows)})
    table = [list(LABELS.values()), *[[r[k] for k in LABELS] for r in rows]]
    if money:
        table.extend([[], list(MONEY.values()), [money[k] for k in MONEY]])
    if export == "csv":
        text = StringIO()
        writer = csv.writer(text, delimiter=";")
        for row in table:
            writer.writerow(["'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                             else v for v in row])
        content, mime = text.getvalue().encode("utf-8-sig"), "text/csv"
    else:
        book = Workbook()
        sheet = book.active
        sheet.title = "Statistiques"
        sheet.freeze_panes = "E2"
        for row in table:
            sheet.append(row)
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = 22
            for cell in column:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
        stream = BytesIO()
        book.save(stream)
        content, mime = stream.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(content, media_type=mime, headers={"Cache-Control": "private, no-store",
        "Content-Disposition": f'attachment; filename="statistiques-{year}.{export}"'})
