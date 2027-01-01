"""Facturation individuelle, encaissements et contre-passations en XOF."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .configuration import module_status
from app.deps import ctx_ready
from .school import Ctx, Form, audit, get, require_roles, run

def enabled(ctx: Ctx = Depends(ctx_ready)):
    module_status("finance", ctx)


router = APIRouter(prefix="/finance", tags=["finance"], dependencies=[Depends(enabled)])
Cashier = Annotated[Ctx, Depends(require_roles("accountant", "direction"))]
Director = Annotated[Ctx, Depends(require_roles("direction"))]
XOF = Annotated[int, Field(strict=True, gt=0, le=9999999999)]


class Charge(Form):
    student: UUID
    label: str = Field(min_length=2, max_length=100)
    amount: XOF
    token: UUID


class Cash(Form):
    amount: XOF
    token: UUID


class Reversal(Form):
    reason: str = Field(min_length=4, max_length=300)


@router.get("")
def ledger(ctx: Cashier):
    return run(ctx, """SELECT i.id,i.invoice_number,i.total_amount,i.issued_at,i.due_date,
        s.first_name,s.last_name,s.matricule,y.label AS year,
        (SELECT string_agg(description, ', ') FROM invoice_lines WHERE invoice_id=i.id) AS label,
        i.total_amount-coalesce(sum(p.amount) FILTER (WHERE p.status='confirmed'),0) AS balance,
        coalesce(json_agg(json_build_object('id',p.id,'number',p.receipt_number,
        'amount',p.amount,'date',p.paid_at,'reason',p.reversal_reason,'status',p.status)
        ORDER BY p.paid_at) FILTER (WHERE p.id IS NOT NULL),'[]') AS receipts
        FROM invoices i JOIN students s ON s.id=i.student_id
        JOIN academic_years y ON y.id=i.academic_year_id
        LEFT JOIN payments p ON p.invoice_id=i.id
        WHERE i.establishment_id=:e AND i.currency='XOF' AND i.status NOT IN ('draft','cancelled')
        GROUP BY i.id,s.id,y.id ORDER BY i.created_at DESC""").mappings().all()


@router.post("/invoices")
def issue(data: Charge, ctx: Cashier):
    year = get(ctx, """SELECT y.id FROM academic_years y JOIN enrollments en
        ON en.academic_year_id=y.id WHERE y.establishment_id=:e AND y.is_current
        AND en.student_id=:student AND en.status='active' FOR SHARE""", student=data.student)
    run(ctx, """INSERT INTO fee_types(establishment_id,code,name)
        VALUES (:e,'INDIVIDUAL','Frais individuels') ON CONFLICT DO NOTHING""")
    invoice = run(ctx, """INSERT INTO invoices(establishment_id,student_id,academic_year_id,
        invoice_number,total_amount,created_by) VALUES (:e,:student,:year,:number,:amount,:u)
        ON CONFLICT (establishment_id,invoice_number) DO NOTHING RETURNING id""",
        student=data.student, year=year.id, number="F-"+data.token.hex,
        amount=data.amount, u=ctx.user.id).scalar()
    if not invoice:
        raise HTTPException(409, "duplicate")
    run(ctx, """INSERT INTO invoice_lines(establishment_id,invoice_id,fee_type_id,
        description,unit_amount,line_total) SELECT :e,:i,id,:label,:amount,:amount
        FROM fee_types WHERE establishment_id=:e AND code='INDIVIDUAL'""",
        i=invoice, label=data.label, amount=data.amount)
    run(ctx, "UPDATE invoices SET status='issued' WHERE id=:i", i=invoice)
    audit(ctx, "invoice.issue", invoice, {"amount": data.amount})
    return {"id": invoice}


@router.post("/invoices/{invoice}/cash")
def collect(invoice: UUID, data: Cash, ctx: Cashier):
    row = get(ctx, """SELECT total_amount FROM invoices WHERE id=:i AND establishment_id=:e
        AND currency='XOF' AND status IN ('issued','partially_paid','overdue','paid')
        FOR UPDATE""", i=invoice)
    paid = run(ctx, """SELECT coalesce(sum(amount),0) FROM payments
        WHERE invoice_id=:i AND status='confirmed'""", i=invoice).scalar_one()
    if paid + data.amount > row.total_amount:
        raise HTTPException(409, "overpayment")
    payment = run(ctx, """INSERT INTO payments(establishment_id,invoice_id,receipt_number,
        amount,method,received_by) VALUES (:e,:i,:number,:amount,'cash',:u)
        ON CONFLICT (establishment_id,receipt_number) DO NOTHING RETURNING id""",
        i=invoice, number="R-"+data.token.hex, amount=data.amount, u=ctx.user.id).scalar()
    if not payment:
        raise HTTPException(409, "duplicate")
    audit(ctx, "payment.cash", payment, {"amount": data.amount})
    return {"id": payment}


@router.post("/receipts/{payment}/reverse")
def reverse(payment: UUID, data: Reversal, ctx: Director):
    get(ctx, """SELECT i.id FROM invoices i JOIN payments p ON p.invoice_id=i.id
        WHERE i.establishment_id=:e AND i.currency='XOF' AND p.id=:p FOR UPDATE OF i""", p=payment)
    changed = run(ctx, """UPDATE payments SET status='reversed',reversal_reason=:reason
        WHERE id=:p AND establishment_id=:e AND status='confirmed' RETURNING id""",
        reason=data.reason, p=payment).scalar()
    if not changed:
        raise HTTPException(409, "already_reversed")
    audit(ctx, "payment.reverse", payment, {"reason": data.reason})
    return {"id": payment}
