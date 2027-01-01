from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path

import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from .school import get, run, audit

fonts = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Vera", str(fonts / "Vera.ttf")))
pdfmetrics.registerFont(TTFont("Vera-Bold", str(fonts / "VeraBd.ttf")))


def average(pairs):
    return sum(n * w for n, w in pairs) / sum(w for _, w in pairs)


def calculate(rows, scale, places, method):
    groups = defaultdict(list)
    for r in rows:
        groups[r.subject_id].append(r)
    lines = []
    totals = []

    def rounded(n):
        return n.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)

    for entries in groups.values():
        row = entries[0]
        mean = average(
            [
                (
                    r.score * scale / r.max_score,
                    1 if method == "simple_average" else r.weight,
                )
                for r in entries
            ]
        )
        totals.append((mean, 1 if method == "simple_average" else row.coefficient))
        detail = "   •   ".join(
            f"{r.title}   ·   {r.score}/{r.max_score.normalize():f} × {r.weight.normalize():f}"
            + (f"   —   {r.comment}" if r.comment else "")
            for r in entries
        )
        lines.append(
            dict(
                label=row.subject,
                average=rounded(mean),
                coefficient=row.coefficient,
                level=None,
                note=detail,
            )
        )
    return lines, rounded(average(totals))


def render(meta, lines, total, version):
    buf = BytesIO()
    doc = Canvas(buf, pagesize=A4)
    doc.setTitle("Bulletin scolaire " + meta.matricule)

    def fit(y, value, font, size):
        width = doc.stringWidth(value, font, size)
        doc.setFont(font, min(size, size * 520 / max(width, 1)))
        doc.drawString(36, y, value)

    def header():
        doc.setFillColorRGB(0.04, 0.21, 0.24)
        doc.rect(0, 746, 596, 96, stroke=0, fill=1)
        doc.setFillColorRGB(1, 1, 1)
        fit(803, meta.school, "Vera-Bold", 15)
        fit(
            775,
            f"BULLETIN SCOLAIRE     /     {meta.year}     /     {meta.period}",
            "Vera",
            11,
        )
        doc.setFillColorRGB(0.06, 0.26, 0.28)
        fit(713, meta.pupil, "Vera-Bold", 13)
        fit(
            690,
            f"{meta.matricule}     /     {meta.group_name}     /     {meta.cycle}",
            "Vera",
            10,
        )
        doc.setFont("Vera", 9)
        doc.drawString(
            36,
            29,
            f"NigerSCHOOL     /     Document confidentiel     /     Version {version}",
        )
        doc.drawRightString(558, 29, f"Page {doc.getPageNumber()}")
        doc.setFillColorRGB(0.9, 0.96, 0.94)
        doc.rect(36, 634, 522, 34, stroke=0, fill=1)
        doc.setFillColorRGB(0.04, 0.32, 0.28)
        doc.setFont("Vera-Bold", 11)
        doc.drawString(
            47,
            647,
            "Matière et évaluations" if total is not None else "Domaine et compétence",
        )
        doc.drawRightString(
            547,
            647,
            f"Coefficient     /     Note sur {meta.scale.normalize():f}"
            if total is not None
            else "Niveau",
        )
        return 611

    y = header()
    levels = {
        "acquired": "Acquis",
        "in_progress": "En cours",
        "not_acquired": "Non acquis",
    }
    for item in lines:
        if y < 115:
            doc.showPage()
            y = header()
        doc.setFont("Vera-Bold", 11)
        doc.drawRightString(
            547,
            y,
            levels[item["level"]]
            if item["level"]
            else f"{item['coefficient']}      /      {item['average']}",
        )
        for value, font, size, width in [
            (item["label"], "Vera-Bold", 11, 350),
            (item["note"] or "", "Vera", 10, 502),
        ]:
            value = " ".join(value.split())
            while value:
                if y < 67:
                    doc.showPage()
                    y = header()
                doc.setFont(font, size)
                n = min(120, len(value))
                while doc.stringWidth(value[:n], font, size) > width:
                    n -= 1
                if n < len(value):
                    n = value.rfind(" ", 0, n + 1) if " " in value[:n] else n
                doc.drawString(47, y, value[:n])
                value = value[n:].lstrip()
                y -= 16
        doc.setStrokeColorRGB(0.82, 0.88, 0.87)
        doc.line(36, y + 4, 558, y + 4)
        y -= 19
    if y < 105:
        doc.showPage()
        y = header()
    doc.setFont("Vera-Bold", 13)
    doc.drawString(
        36,
        y,
        "Bilan des compétences"
        if total is None
        else f"Moyenne générale     {total} / {meta.scale.normalize():f}",
    )
    doc.setFont("Vera", 9)
    doc.drawString(
        36, y - 21, "Résultats publiés par la direction   •   " + str(meta.published)
    )
    doc.save()
    return buf.getvalue()


def issue(ctx, sheet, sid):
    meta = get(
        ctx,
        """SELECT s.matricule,s.first_name||' '||s.last_name pupil,c.name group_name,
      y.label AS year,p.name AS period,k.name cycle,a.name school,g.id scheme,g.scale_max AS scale,
      g.rounding_decimals places,g.calculation_method AS method,current_date published
      FROM students s JOIN establishments a ON s.establishment_id=a.id JOIN school_classes c ON c.id=:c
      JOIN academic_years y ON y.id=c.academic_year_id JOIN academic_periods p ON p.id=:p
      JOIN cycles k ON k.id=:k LEFT JOIN grading_schemes g ON g.cycle_id=k.id AND g.is_default AND g.status='active'
      WHERE s.id=:sid FOR UPDATE OF s""",
        sid=sid,
        c=sheet.class_id,
        p=sheet.period,
        k=sheet.cycle_id,
    )
    args = dict(sid=sid, c=sheet.class_id, p=sheet.period, y=sheet.academic_year_id)
    if sheet.skill:
        lines = (
            run(
                ctx,
                """SELECT d.name||' / '||k.label AS label,NULL AS coefficient,NULL AS average,r.level,r.observation note
            FROM competency_assessments r JOIN competencies k ON k.id=r.competency_id JOIN competency_domains d ON d.id=k.domain_id
            WHERE r.class_id=:c AND r.student_id=:sid AND r.academic_period_id=:p AND r.status='published' ORDER BY d.name,k.label""",
                **args,
            )
            .mappings()
            .all()
        )
        total = None
    else:
        rows = (
            run(
                ctx,
                """SELECT s.id subject_id,s.name subject,cs.coefficient,e.title,e.max_score,e.coefficient AS weight,r.score,r.comment
            FROM grades r JOIN evaluations e ON e.id=r.evaluation_id JOIN teaching_assignments a ON a.id=e.teaching_assignment_id
            JOIN subjects s ON s.id=a.subject_id JOIN class_subjects cs ON cs.subject_id=s.id AND cs.class_id=a.class_id
            WHERE r.student_id=:sid AND a.class_id=:c AND e.academic_period_id=:p AND r.status='published'
            ORDER BY s.name,e.evaluation_date,e.id""",
                **args,
            )
            .mappings()
            .all()
        )
        lines, total = calculate(rows, meta.scale, meta.places, meta.method)
    version = run(
        ctx,
        """SELECT coalesce(max(version),0)+1 FROM report_cards WHERE student_id=:sid AND academic_year_id=:y AND academic_period_id=:p""",
        **args,
    ).scalar()
    card = run(
        ctx,
        """INSERT INTO report_cards(establishment_id,student_id,class_id,academic_year_id,academic_period_id,grading_scheme_id,
        general_average,version,generated_at,pdf_data) VALUES(:e,:sid,:c,:y,:p,:scheme,:total,:v,now(),:pdf) RETURNING id""",
        **args,
        scheme=meta.scheme,
        total=total,
        v=version,
        pdf=render(meta, lines, total, version),
    ).scalar_one()
    for line in lines:
        run(
            ctx,
            """INSERT INTO report_card_lines(establishment_id,report_card_id,label,coefficient,average,level,appreciation)
            VALUES(:e,:id,:label,:coefficient,:average,:level,:note)""",
            id=card,
            **line,
        )
    run(
        ctx,
        "UPDATE report_cards SET status='published',published_at=now() WHERE id=:id",
        id=card,
    )
    audit(ctx, "report_published", card, {"version": version})
