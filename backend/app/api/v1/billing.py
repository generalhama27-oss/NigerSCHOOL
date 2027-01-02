"""Échéances par niveau, facturation de classe et contrôle de caisse."""
from datetime import date
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field

from .finance import Cashier, Director, XOF, enabled
from .school import Ctx, Form, audit, get, require_roles, run
from .money_pdf import render
from .configuration import settings
from app.branding import identity

router = APIRouter(tags=["finance"])
staff = APIRouter(prefix="/finance", dependencies=[Depends(enabled)])
Parent = Annotated[Ctx, Depends(require_roles("parent"))]


class Rate(Form):
    level: UUID
    label: str = Field(min_length=2, max_length=100)
    amount: XOF
    due: date


class Count(Form):
    day: date
    counted: int = Field(strict=True, ge=-99999999999999, le=99999999999999)
    note: str = Field(default="", max_length=300)


@staff.get("/rates")
def rates(ctx: Cashier):
    groups = run(ctx, """SELECT c.id,c.name,c.level_id,l.name AS level,y.start_date,y.end_date
        FROM school_classes c JOIN levels l ON l.id=c.level_id
        JOIN academic_years y ON y.id=c.academic_year_id
        WHERE c.establishment_id=:e AND y.is_current AND c.status='active' ORDER BY c.name""")
    fees = run(ctx, """SELECT f.id,f.level_id,t.name,f.amount,f.due_date FROM fee_structures f
        JOIN fee_types t ON t.id=f.fee_type_id JOIN academic_years y ON y.id=f.academic_year_id
        WHERE f.establishment_id=:e AND y.is_current ORDER BY f.due_date,t.name""")
    return dict(groups=groups.mappings().all(), fees=fees.mappings().all())


@staff.post("/rates")
def rate(data: Rate, ctx: Director):
    year = get(ctx, """SELECT y.id FROM academic_years y JOIN levels l ON l.establishment_id=y.establishment_id
        WHERE l.id=:l AND y.establishment_id=:e AND y.is_current AND :d BETWEEN y.start_date AND y.end_date
        FOR SHARE""", l=data.level, d=data.due)
    kind = run(ctx, """INSERT INTO fee_types(establishment_id,code,name)
        VALUES (:e,:code,:name)
        RETURNING id""", name=data.label, code="T"+uuid4().hex[:24]).scalar_one()
    # Serialise submissions of the same label and date within this level.
    run(ctx, "SELECT pg_advisory_xact_lock(hashtext(:key))", key=str(data.level)+str(data.due))
    if run(ctx, """SELECT 1 FROM fee_structures f JOIN fee_types t ON t.id=f.fee_type_id
        WHERE f.level_id=:l AND f.academic_year_id=:y AND f.due_date=:d AND lower(t.name)=lower(:name)""",
        l=data.level, y=year.id, d=data.due, name=data.label).first():
        raise HTTPException(409, "duplicate")
    key = run(ctx, """INSERT INTO fee_structures(establishment_id,academic_year_id,level_id,
        fee_type_id,amount,due_date) VALUES (:e,:y,:l,:k,:a,:d) RETURNING id""",
        y=year.id,l=data.level,k=kind,a=data.amount,d=data.due).scalar_one()
    audit(ctx,"fee.create",key,{"amount":data.amount,"due":str(data.due)})
    return {"id":key}


@staff.post("/rates/{fee}/withdraw")
def withdraw(fee: UUID, ctx: Director):
    row = get(ctx, """SELECT f.* FROM fee_structures f JOIN academic_years y ON y.id=f.academic_year_id
        WHERE f.id=:f AND f.establishment_id=:e AND y.is_current FOR UPDATE OF f""", f=fee)
    if run(ctx, "SELECT 1 FROM invoices WHERE installment_id=:f", f=fee).first():
        raise HTTPException(409, "fee_in_use")
    run(ctx, "DELETE FROM fee_structures WHERE id=:f", f=fee)
    audit(ctx, "fee.withdraw", fee, {"amount":int(row.amount),"due":str(row.due_date)})
    return {"id":fee}


@staff.post("/batch/{group}/{fee}")
def batch(group: UUID, fee: UUID, ctx: Cashier):
    rate = get(ctx, """SELECT f.*,t.name FROM fee_structures f JOIN fee_types t ON t.id=f.fee_type_id
        JOIN school_classes c ON c.level_id=f.level_id AND c.academic_year_id=f.academic_year_id
        JOIN academic_years y ON y.id=f.academic_year_id WHERE c.id=:g AND f.id=:f
        AND f.establishment_id=:e AND y.is_current AND c.status='active' AND f.amount>0 FOR SHARE""",
        g=group,f=fee)
    ids = run(ctx, """INSERT INTO invoices(establishment_id,student_id,academic_year_id,
        installment_id,invoice_number,total_amount,due_date,created_by)
        SELECT :e,student_id,:y,:f,'F-'||gen_random_uuid(),:a,:d,:u
        FROM enrollments WHERE class_id=:g AND status='active' AND establishment_id=:e ORDER BY student_id
        ON CONFLICT(student_id,installment_id) DO NOTHING RETURNING id""",
        g=group,y=rate.academic_year_id,f=fee,a=rate.amount,d=rate.due_date,u=ctx.user.id).scalars().all()
    if ids:
        run(ctx, """INSERT INTO invoice_lines(establishment_id,invoice_id,fee_type_id,description,unit_amount,line_total)
            SELECT :e,id,:k,:name,total_amount,total_amount FROM invoices WHERE id=ANY(:ids)""",
            ids=ids,k=rate.fee_type_id,name=rate.name)
        run(ctx,"UPDATE invoices SET status='issued' WHERE id=ANY(:ids)",ids=ids)
        audit(ctx,"invoice.batch",fee,{"class":str(group),"created":len(ids)})
    return {"created":len(ids)}


@staff.get("/cashbook/{day}")
def cashbook(day: date, ctx: Cashier):
    row = get(ctx, """SELECT (now() AT TIME ZONE 'Africa/Niamey')::date AS today,
        coalesce(sum(p.amount) FILTER(WHERE (p.paid_at AT TIME ZONE 'Africa/Niamey')::date=:day),0) AS gross,
        coalesce(sum(p.amount) FILTER(WHERE (a.created_at AT TIME ZONE 'Africa/Niamey')::date=:day),0) AS reversed
        FROM payments p LEFT JOIN audit_logs a ON a.entity_id=p.id AND a.action='payment.reverse'
        WHERE p.establishment_id=:e AND p.method='cash' AND p.status IN ('confirmed','reversed')""", day=day)
    history = run(ctx, """SELECT a.created_at,a.after_data AS data,u.username FROM audit_logs a
        JOIN users u ON u.id=a.user_id WHERE a.establishment_id=:e AND a.action='cash.count'
        AND a.after_data->>'day'=:d ORDER BY a.id DESC""",d=str(day)).mappings().all()
    return dict(**row,expected=row.gross-row.reversed,history=history)


@staff.post("/counts")
def count(data: Count, ctx: Cashier):
    book = cashbook(data.day,ctx)
    gap = data.counted-int(book["expected"])
    if data.day>book["today"] or (gap and not data.note):
        raise HTTPException(422,"count_invalid")
    entry = dict(**data.model_dump(mode="json"),expected=int(book["expected"]),gap=gap)
    audit(ctx,"cash.count",uuid4(),entry)
    return entry


@router.get("/family/billing")
def family(ctx: Parent):
    return run(ctx,"SELECT * FROM family_billing()").mappings().all()


def document(row, receipt, brand):
    payment = None
    if receipt:
        payment = next((r for r in row.receipts if r["id"]==str(receipt)),None)
        if not payment:
            raise HTTPException(404,"not_found")
    return Response(render(row,payment,identity(brand)),media_type="application/pdf",headers={"Cache-Control":"private, no-store"})


@staff.get("/documents/{invoice}.pdf")
def pdf(invoice: UUID,ctx: Cashier,receipt: UUID | None=None):
    return document(get(ctx,"SELECT * FROM billing_documents WHERE id=:i AND school_id=:e",i=invoice),receipt,settings(ctx))


@router.get("/family/billing/{invoice}.pdf")
def parent_pdf(invoice: UUID,ctx: Parent,receipt: UUID | None=None):
    row = get(ctx,"SELECT * FROM family_billing() WHERE id=:i",i=invoice)
    return document(row,receipt,run(ctx,"SELECT family_identity(:school)",school=row.school_id).scalar_one())


router.include_router(staff)
