import base64
import hashlib
import json
from io import BytesIO
from uuid import UUID
from zipfile import ZipFile

from fastapi import APIRouter, HTTPException, Response
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from PIL import Image, ImageOps
from pydantic import Field, ValidationError
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from app.branding import draw_brand, foreground, identity
from .configuration import settings

from .school import Enrollment, Family, Form, Write, audit, detail, enroll, get, run

router = APIRouter(tags=["school"])
headers = {"Cache-Control": "private, no-store"}
columns = [
    "Matricule",
    "Prénom",
    "Nom",
    "Naissance",
    "Prénom parent",
    "Nom parent",
    "Téléphone",
    "Lien",
]


class Upload(Form):
    data: str = Field(max_length=5600000)

    def stream(self):
        try:
            return BytesIO(base64.b64decode(self.data, validate=True))
        except ValueError:
            raise HTTPException(422, "invalid_file") from None


def portrait(ctx, sid):
    return get(
        ctx, "SELECT portrait FROM students WHERE id=:s AND establishment_id=:e", s=sid
    ).portrait


@router.get("/students/{sid}/photo")
def photo(sid: UUID, ctx: Family):
    content = portrait(ctx, sid)
    if not content:
        raise HTTPException(404, "not_found")
    return Response(content, media_type="image/jpeg", headers=headers)


def store(ctx, sid, value):
    get(
        ctx,
        "UPDATE students SET portrait=:v WHERE id=:s AND establishment_id=:e RETURNING id",
        s=sid,
        v=value,
    )
    audit(ctx, "photo_updated", sid, {"present": bool(value)})
    return {"ok": True}


@router.delete("/students/{sid}/photo")
def remove(sid: UUID, ctx: Write):
    return store(ctx, sid, None)


@router.post("/students/{sid}/photo")
def save(sid: UUID, data: Upload, ctx: Write):
    output = BytesIO()
    try:
        with Image.open(data.stream(), formats=["JPEG", "PNG"]) as image:
            if image.width * image.height > 12000000:
                raise ValueError
            image.thumbnail((480, 600))
            ImageOps.exif_transpose(image).convert("RGB").save(
                output, "JPEG", quality=85
            )
    except Exception:
        raise HTTPException(422, "invalid_file") from None
    return store(ctx, sid, output.getvalue())


def group(ctx, cid):
    return get(
        ctx,
        """SELECT c.name,y.label FROM school_classes c JOIN academic_years y
        ON y.id=c.academic_year_id WHERE c.id=:c AND c.establishment_id=:e""",
        c=cid,
    )


def roster(ctx, cid):
    return run(
        ctx,
        """SELECT s.matricule,s.first_name,s.last_name,s.birth_date,p.first_name,p.last_name,
        p.phone,l.relationship FROM enrollments e JOIN students s ON s.id=e.student_id
        LEFT JOIN student_parents l ON l.student_id=s.id AND l.is_primary_contact
        LEFT JOIN parents p ON p.id=l.parent_id WHERE e.class_id=:c AND e.establishment_id=:e
        AND e.status IN ('active','completed') ORDER BY s.last_name,s.first_name,s.matricule""",
        c=cid,
    )


def pdf(ctx, title, lines, picture=None):
    stream = BytesIO()
    doc = Canvas(stream, pagesize=A4)
    doc.setTitle(title)
    brand = identity(settings(ctx))
    school = get(ctx, "SELECT name FROM establishments WHERE id=:e").name
    y = 0
    for line in [title, *lines]:
        if y < 65:
            if y:
                doc.showPage()
            doc.setFillColor(brand["color"])
            doc.rect(0, 750, 596, 92, fill=1, stroke=0)
            doc.setFillColor(foreground(brand["color"]))
            doc.setFont("Vera-Bold", min(15, 15*445/max(1,doc.stringWidth(school,"Vera-Bold",15))))
            doc.drawString(36, 795, school)
            doc.setFont("Helvetica", 10)
            doc.drawString(36, 772, "Scolarité")
            doc.setFillColor(brand["color"])
            doc.setFillColor("#203849")
            draw_brand(doc, 36, 23, brand, 750)
            doc.drawRightString(558, 30, f"Confidentiel    /    {doc.getPageNumber()}")
            if picture and doc.getPageNumber() == 1:
                doc.drawImage(
                    ImageReader(BytesIO(picture)),
                    458,
                    605,
                    98,
                    125,
                    preserveAspectRatio=True,
                )
            y = 715
        font = "Helvetica-Bold" if line == title else "Helvetica"
        size = 15 if line == title else 11
        doc.setFont(font, size)
        while line:
            n = len(line)
            while doc.stringWidth(line[:n], font, size) > 410:
                n -= 1
            doc.drawString(36, y, line[:n])
            y -= 18
            line = line[n:]
        y -= 6
    doc.save()
    return Response(stream.getvalue(), media_type="application/pdf", headers=headers)


@router.get("/students/{sid}/sheet.pdf")
def sheet(sid: UUID, ctx: Family):
    s = detail(sid, ctx)
    lines = [
        s["first_name"] + " " + s["last_name"],
        "Naissance   " + str(s["birth_date"] or "-"),
        "Contacts",
    ]
    for g in s["guardians"]:
        p = get(ctx, "SELECT * FROM parents WHERE id=:p", p=g.parent)
        lines.append(f"{g.relationship}   {p.first_name} {p.last_name}   {p.phone}")
    lines.append("Parcours scolaire")
    labels = dict(
        active="Inscrit",
        completed="Terminé",
        transferred="Transféré",
        pending="En attente",
    )
    lines.extend(
        f"{h.year}   {h.class_name}   {labels.get(h.status, h.status)}"
        for h in s["history"]
    )
    return pdf(ctx, "Fiche élève   /   " + s["matricule"], lines, portrait(ctx, sid))


@router.get("/school-classes/{cid}/list.pdf")
def listing(cid: UUID, ctx: Family):
    g = group(ctx, cid)
    return pdf(
        ctx,
        f"{g.name}   /   {g.label}",
        [f"{r[0]}     {r[2]} {r[1]}" for r in roster(ctx, cid)],
    )


def workbook(rows):
    book = Workbook()
    ws = book.active
    ws.title = "Élèves"
    ws.append(columns)
    ws.freeze_panes = "B2"
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="103B49")
        ws.column_dimensions[cell.column_letter].width = 24
    for row in rows:
        ws.append(list(row))
        for cell in ws[ws.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    ws.auto_filter.ref = ws.dimensions
    buf = BytesIO()
    book.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.get("/school-classes/{cid}/export.xlsx")
def export(cid: UUID, ctx: Family):
    group(ctx, cid)
    audit(ctx, "class_export", cid, {})
    return workbook(roster(ctx, cid))


@router.get("/school-classes/{cid}/template.xlsx")
def template(cid: UUID, ctx: Write):
    group(ctx, cid)
    return workbook([])


def parse(data):
    stream = data.stream()
    try:
        with ZipFile(stream) as archive:
            if (
                len(archive.infolist()) > 100
                or sum(i.file_size for i in archive.infolist()) > 8000000
            ):
                raise ValueError
        book = load_workbook(stream, read_only=True, keep_links=False)
        if len(book.worksheets) != 1:
            raise ValueError
        ws = book.active
        ws.reset_dimensions()
        rows = []
        for i, row in enumerate(ws.rows):
            if i > 500 or len(row) > 8 or any(c.data_type in ("f", "e") for c in row):
                raise ValueError
            values = [str(c.value).strip() if c.value is not None else "" for c in row]
            if not i:
                if values != columns:
                    raise ValueError
            elif any(values):
                rows.append(values + [""] * (8 - len(values)))
        book.close()
        if not rows:
            raise ValueError
        return rows
    except Exception:
        raise HTTPException(422, "invalid_file") from None


@router.post("/school-classes/{cid}/import")
def ingest(cid: UUID, data: Upload, ctx: Write):
    group(ctx, cid)
    rows = parse(data)
    digest = hashlib.sha256((str(cid) + json.dumps(rows)).encode()).hexdigest()
    if not run(
        ctx,
        """INSERT INTO school_imports VALUES(:e,:d)
        ON CONFLICT DO NOTHING RETURNING digest""",
        d=digest,
    ).first():
        raise HTTPException(409, "duplicate_import")
    for code, first, last, birth, pfirst, plast, phone, relation in rows:
        if code:
            student = get(
                ctx,
                """SELECT id FROM students WHERE establishment_id=:e AND matricule=:m
                AND first_name=:f AND last_name=:l""",
                m=code,
                f=first,
                l=last,
            ).id
        else:
            parent = dict(first_name=pfirst, last_name=plast, phone=phone)
            student = dict(
                student=dict(
                    first_name=first, last_name=last, birth_date=birth or None
                ),
                guardians=[
                    dict(parent=parent, relationship=relation, primary=True, legal=True)
                ],
            )
        try:
            enroll(Enrollment(class_id=cid, student=student), ctx)
        except ValidationError:
            raise HTTPException(422, "invalid_file") from None
    audit(ctx, "class_import", cid, {"count": len(rows)})
    return {"count": len(rows)}
