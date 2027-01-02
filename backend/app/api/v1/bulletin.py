from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path

import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from app.branding import draw_brand, foreground, identity
from .configuration import settings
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
        scored = [r for r in entries if r.score is not None]
        mean = (
            average(
                [
                    (
                        r.score * scale / r.max_score,
                        1 if method == "simple_average" else r.weight,
                    )
                    for r in scored
                ]
            )
            if scored
            else None
        )
        if scored:
            totals.append((mean, 1 if method == "simple_average" else row.coefficient))
        detail = "   •   ".join(
            (
                f"{r.title} · {EXCEPTIONS[r.exception]}"
                if r.exception
                else f"{r.title}   ·   {r.score}/{r.max_score.normalize():f} × {r.weight.normalize():f}"
            )
            + (f"   —   {r.comment}" if r.comment else "")
            for r in entries
        )
        lines.append(
            dict(
                label=row.subject,
                average=rounded(mean) if scored else None,
                coefficient=row.coefficient,
                level=None,
                note=detail,
            )
        )
    return lines, rounded(average(totals)) if totals else None


EXCEPTIONS = {"absent": "Absent", "exempt": "Dispensé"}
DECISIONS = {
    "promote": "Passage",
    "repeat": "Redoublement",
    "defer": "Décision différée",
}


def render(meta, lines, total, version, rank, count, decision, brand, sample=False):
    numeric = meta.scale is not None
    buf = BytesIO()
    doc = Canvas(buf, pagesize=A4)
    doc.setTitle("Bulletin scolaire " + meta.matricule)

    def fit(y, value, font, size):
        width = doc.stringWidth(value, font, size)
        doc.setFont(font, min(size, size * (445 if y >= 746 else 520) / max(width, 1)))
        doc.drawString(36, y, value)

    def header():
        doc.setFillColor(brand["color"])
        doc.rect(0, 746, 596, 96, stroke=0, fill=1)
        doc.setFillColor(foreground(brand["color"]))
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
            f"Document confidentiel     /     Version {version}",
        )
        draw_brand(doc, 366, 22, brand, 746)
        doc.drawRightString(558, 29, f"Page {doc.getPageNumber()}")
        doc.setFillColorRGB(0.9, 0.96, 0.94)
        doc.rect(36, 634, 522, 34, stroke=0, fill=1)
        doc.setFillColorRGB(0.04, 0.32, 0.28)
        doc.setFont("Vera-Bold", 11)
        doc.drawString(
            47,
            647,
            "Matière et évaluations" if numeric else "Domaine et compétence",
        )
        doc.drawRightString(
            547,
            647,
            f"Coefficient     /     Note sur {meta.scale.normalize():f}"
            if numeric
            else "Niveau",
        )
        return 611

    y = header()
    levels = {
        "acquired": "Acquis",
        "in_progress": "En cours",
        "not_acquired": "Non acquis",
        **EXCEPTIONS,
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
            else (
                f"{item['coefficient']}      /      {item['average']}"
                if item["average"] is not None
                else "Non noté"
            ),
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
    if y < 142:
        doc.showPage()
        y = header()
    doc.setFont("Vera-Bold", 13)
    label = (
        "Bilan des compétences"
        if not numeric
        else (
            "Non classé"
            if total is None
            else f"Moyenne générale     {total} / {meta.scale.normalize():f}"
        )
    )
    doc.drawString(36, y, label)
    if rank:
        doc.drawRightString(558, y, f"Rang   {rank} / {count}")
    if decision:
        doc.setFont("Vera-Bold", 11)
        y -= 24
        doc.drawString(36, y, "Conseil de classe     /     " + DECISIONS[decision])
    doc.setFont("Vera", 9)
    doc.drawString(
        36, y - 22, "SPÉCIMEN   •   Sans valeur officielle" if sample else "Résultats publiés par la direction   •   " + str(meta.published)
    )
    doc.save()
    return buf.getvalue()


def metadata(ctx, sheet, sid):
    return get(
        ctx,
        """SELECT s.matricule,s.first_name||' '||s.last_name pupil,c.name group_name,
      y.label AS year,coalesce(p.name,'Bilan annuel') AS period,k.name cycle,a.name school,g.id scheme,g.scale_max AS scale,
      g.rounding_decimals places,g.calculation_method AS method,current_date published
      FROM students s JOIN establishments a ON s.establishment_id=a.id JOIN school_classes c ON c.id=:c
      JOIN academic_years y ON y.id=c.academic_year_id LEFT JOIN academic_periods p ON p.id=:p
      JOIN cycles k ON k.id=:k LEFT JOIN grading_schemes g ON g.cycle_id=k.id AND g.is_default AND g.status='active'
      WHERE s.id=:sid FOR UPDATE OF s""",
        sid=sid,
        c=sheet.class_id,
        p=sheet.period,
        k=sheet.cycle_id,
    )


def period_summary(ctx, sheet, sid, meta):
    args = dict(sid=sid, c=sheet.class_id, p=sheet.period, y=sheet.academic_year_id)
    if sheet.skill:
        lines = (
            run(
                ctx,
                """SELECT d.name||' / '||k.label AS label,NULL AS coefficient,NULL AS average,coalesce(r.exception,r.level) level,r.observation note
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
                """SELECT s.id subject_id,s.name subject,cs.coefficient,e.title,e.max_score,e.coefficient AS weight,r.score,r.comment,r.exception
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
    return lines, total


def ranks(values):
    ordered = sorted((v for v in values.values() if v is not None), reverse=True)
    positions = {v: pos for pos, v in reversed(list(enumerate(ordered, 1)))}
    return {sid: positions.get(v) for sid, v in values.items()}, len(ordered)


def issue_class(ctx, sheet, affected):
    get(ctx, "SELECT id FROM school_classes WHERE id=:c FOR UPDATE", c=sheet.class_id)
    previous = {
        r.student_id: r
        for r in run(
            ctx,
            """SELECT DISTINCT ON (student_id) student_id,general_average,class_rank,ranked_count
        FROM report_cards r WHERE r.class_id=:c AND academic_period_id=:p AND status='published'
        AND EXISTS(SELECT 1 FROM enrollments e WHERE e.student_id=r.student_id AND e.class_id=r.class_id AND e.status='active')
        ORDER BY student_id,version DESC""",
            c=sheet.class_id,
            p=sheet.period,
        ).mappings()
    }
    summaries = {}
    values = {sid: r.general_average for sid, r in previous.items()}
    for sid in sorted(affected):
        meta = metadata(ctx, sheet, sid)
        lines, total = period_summary(ctx, sheet, sid, meta)
        summaries[sid] = (meta, lines, total)
        values[sid] = total
    positions, count = ranks(values)
    for sid in sorted(values):
        rank = positions[sid]
        if sid not in summaries:
            old = previous[sid]
            if old.class_rank == rank and old.ranked_count == count:
                continue
            meta = metadata(ctx, sheet, sid)
            summaries[sid] = (meta, *period_summary(ctx, sheet, sid, meta))
        store_card(ctx, sheet, sid, *summaries[sid], rank, count)


def store_card(
    ctx, sheet, sid, meta, lines, total, rank, count, decision=None, sources=None
):
    args = dict(sid=sid, c=sheet.class_id, p=sheet.period, y=sheet.academic_year_id)
    version = run(
        ctx,
        """SELECT coalesce(max(version),0)+1 FROM report_cards WHERE student_id=:sid AND academic_year_id=:y AND academic_period_id IS NOT DISTINCT FROM :p""",
        **args,
    ).scalar()
    card = run(
        ctx,
        """INSERT INTO report_cards(establishment_id,student_id,class_id,academic_year_id,academic_period_id,grading_scheme_id,
        general_average,version,generated_at,pdf_data,class_rank,ranked_count,decision,source_cards) VALUES(:e,:sid,:c,:y,:p,:scheme,:total,:v,now(),:pdf,:rank,:count,:decision,:sources) RETURNING id""",
        **args,
        scheme=meta.scheme,
        total=total,
        v=version,
        pdf=render(meta, lines, total, version, rank, count, decision, identity(settings(ctx))),
        rank=rank,
        count=count,
        decision=decision,
        sources=sources,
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

    return card


def specimen(name, brand, hundred=False):
    """Même mise en page que les bulletins publiés, sans accès aux dossiers."""
    from types import SimpleNamespace

    meta = SimpleNamespace(
        scale=Decimal(100 if hundred else 20), school=name, year="2026-2027",
        period="Semestre 1" if hundred else "Trimestre 1", group_name="6e A",
        cycle="Collège", pupil="Amina Démo" if hundred else "Aïssa Démo",
        matricule="SPÉCIMEN   •   DONNÉES FICTIVES", published="")
    notes = [
        ("Français", "Lecture expressive. Continuer à soigner les accords."),
        ("Mathématiques", "Les fractions sont bien maîtrisées."),
        ("Sciences", "Observations précises et travail régulier."),
        ("Histoire et géographie", "Bonne analyse des cartes et des documents."),
        ("Anglais", "Des progrès à l’oral. Poursuivre la lecture à voix haute."),
        ("Éducation physique", "Participation active et esprit d’équipe."),
    ]
    marks = [72, 75, 66, 68, 60, 74] if hundred else [15, 16, 13, 14, 12, 16]
    lines = [dict(label=label, note=note, coefficient=1, average=mark, level=None)
             for (label, note), mark in zip(notes, marks)]
    return render(meta, lines, round(sum(marks)/6, 2), 1, 2, 20 if hundred else 25,
                  None, brand, sample=True)
