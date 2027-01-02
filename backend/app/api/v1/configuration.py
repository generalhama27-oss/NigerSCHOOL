"""Configuration atomique, toujours dans la session de l'établissement connecté."""
import hashlib
import secrets
from uuid import UUID
from app.db.session import tenant_session
from app.branding import identity, png
import json
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Response, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.deps import Ctx, ctx_ready, require_roles

router = APIRouter(prefix="/configuration", tags=["configuration"])
Direction = Annotated[Ctx, Depends(require_roles("direction"))]
Level = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Module = Literal["finance", "attendance", "assignments", "messages", "discipline", "documents"]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Cycle(Form):
    code: str = Field(pattern=r"^[A-Z0-9_-]{1,20}$")
    name: str = Field(min_length=1, max_length=80)
    levels: list[Level] = Field(min_length=1, max_length=40)
    scale: int | None = Field(ge=1, le=9999)
    periods: Literal[2, 3]


class VisualIdentity(Form):
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    accent: str = Field(default="#ed842f", pattern=r"^#[0-9a-fA-F]{6}$")
    white_label: bool = Field(default=False, strict=True)
    motto: str = Field(default="", max_length=60, pattern=r"^[^\p{C}]*$")
    logo: str = Field(max_length=180000)

    @model_validator(mode="after")
    def validate_image(self):
        if self.logo:
            png(self.logo)
        return self


class Preview(VisualIdentity):
    name: str = Field(min_length=1, max_length=180)
    hundred: bool = False


@router.post("/preview.pdf")
def preview(data: Preview, ctx: Direction):
    from .bulletin import specimen
    return Response(specimen(data.name, identity(data.model_dump()), data.hundred),
                    media_type="application/pdf", headers={"Cache-Control": "private, no-store"})


class Configuration(VisualIdentity):
    revision: int = Field(ge=0)
    name: str = Field(min_length=1, max_length=180)
    city: str = Field(min_length=1, max_length=100)
    address: str = Field(max_length=500)
    phone: str = Field(max_length=40)
    email: str = Field(max_length=180, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")
    language: Literal["fr", "en", "ha"]
    pattern: str = Field(max_length=40, pattern=r"^[A-Za-z0-9_-]+[-/](\{YYYY\}|\{YY\})[-/]\{N{4,9}\}$")
    start: date
    end: date
    cycles: list[Cycle] = Field(min_length=1, max_length=20)
    modules: list[Module] = Field(max_length=6)

    @model_validator(mode="after")
    def valid(self):
        if not 90 <= (self.end - self.start).days <= 366:
            raise ValueError("La durée de l’année doit être comprise entre 90 et 366 jours.")
        if len(set(self.modules)) != len(self.modules) or len({c.code for c in self.cycles}) != len(self.cycles):
            raise ValueError("Cycle ou module en double.")
        for cycle in self.cycles:
            if len(set(x.casefold() for x in cycle.levels)) != len(cycle.levels):
                raise ValueError("Niveaux en double.")
            if cycle.code == "MAT" and cycle.scale is not None:
                raise ValueError("La maternelle utilise les compétences.")
        return self


def run(ctx, sql, **params):
    return ctx.session.execute(text(sql), dict(e=ctx.user.establishment_id, **params))


def settings(ctx, lock=False):
    sql = "SELECT settings FROM establishment_settings WHERE establishment_id=:e"
    return run(ctx, sql + (" FOR UPDATE" if lock else "")).scalar_one().get("configuration", {})


@router.get("")
def read(ctx: Direction):
    prefs = settings(ctx)
    school = run(ctx, """SELECT code,name,city,coalesce(address,'') address,
        coalesce(phone,'') phone,coalesce(email,'') email,matricule_pattern AS pattern
        FROM establishments JOIN establishment_settings ON establishment_id=id WHERE id=:e""").mappings().one()
    year = run(ctx, "SELECT * FROM academic_years WHERE establishment_id=:e AND is_current").first()
    cycles = []
    for c in run(ctx, "SELECT * FROM cycles WHERE establishment_id=:e ORDER BY display_order"):
        levels = run(ctx, "SELECT code FROM levels WHERE cycle_id=:cid ORDER BY display_order", cid=c.id).scalars().all()
        scale = run(ctx, "SELECT scale_max FROM grading_schemes WHERE cycle_id=:cid AND is_default", cid=c.id).scalar()
        count = run(ctx, """SELECT count(*) FROM academic_periods WHERE academic_year_id=:y
            AND (cycle_id=:cid OR cycle_id IS NULL) GROUP BY cycle_id ORDER BY cycle_id NULLS LAST LIMIT 1""",
            cid=c.id, y=year.id if year else None).scalar()
        cycles.append(dict(code=c.code, name=c.name, levels=levels, periods=count or 3,
                           scale=None if c.assessment_mode == "competency" else int(scale or 20)))
    return dict(**school, cycles=cycles, start=year.start_date if year else None,
                end=year.end_date if year else None, revision=prefs.get("revision", 0),
                **identity(prefs),
                language=prefs.get("language", "fr"), modules=prefs.get("modules", []))


@router.get("/modules/{module}")
def module_status(module: Module, ctx: Ctx = Depends(ctx_ready)):
    if module not in settings(ctx).get("modules", []):
        raise HTTPException(403, "Module désactivé dans cet établissement.")
    return {"module": module, "enabled": True}


def save_structure(ctx, data, old):
    year = run(ctx, "SELECT id FROM academic_years WHERE establishment_id=:e AND is_current").scalar()
    if year and (old["start"], old["end"]) != (data.start, data.end):
        raise HTTPException(409, "Les dates de l’année en cours sont protégées.")
    if not year:
        year = run(ctx, """INSERT INTO academic_years(establishment_id,label,start_date,end_date,is_current)
            VALUES (:e,:label,:a,:b,true) RETURNING id""", label=f"{data.start.year}-{data.end.year}",
            a=data.start, b=data.end).scalar_one()
    previous = {c["code"]: c for c in old["cycles"]}
    if previous.keys() - {c.code for c in data.cycles}:
        raise HTTPException(409, "Impossible de supprimer un cycle existant.")
    for rank, cycle in enumerate(data.cycles, 1):
        before = previous.get(cycle.code)
        if before and (not set(before["levels"]).issubset(cycle.levels)
                       or (before["scale"] is None) != (cycle.scale is None)):
            raise HTTPException(409, "Conservez les niveaux et le mode d’évaluation existants.")
        cid = run(ctx, """INSERT INTO cycles(establishment_id,code,name,display_order,assessment_mode)
            VALUES (:e,:code,:name,:rank,:mode) ON CONFLICT (establishment_id,code)
            DO UPDATE SET name=excluded.name,display_order=excluded.display_order RETURNING id""",
            code=cycle.code, name=cycle.name, rank=rank, mode="numeric" if cycle.scale else "competency").scalar_one()
        if before and (before["periods"],before["scale"]) != (cycle.periods,cycle.scale):
            if run(ctx, """SELECT 1 FROM result_sheets r JOIN teaching_assignments a ON a.id=r.lesson
                JOIN class_cycle cc ON cc.class_id=a.class_id
                WHERE cc.cycle_id=:cycle AND cc.academic_year_id=:year LIMIT 1""",
                cycle=cid, year=year).first():
                raise HTTPException(409, "Des évaluations utilisent déjà les périodes et le barème de ce cycle.")
        for position, level in enumerate(cycle.levels, 1):
            run(ctx, """INSERT INTO levels(establishment_id,cycle_id,code,name,display_order)
                VALUES (:e,:cid,:level,:level,:position) ON CONFLICT (cycle_id,code)
                DO UPDATE SET display_order=excluded.display_order""", cid=cid, level=level, position=position)
        if cycle.scale:
            scheme = run(ctx, "SELECT id,scale_max FROM grading_schemes WHERE cycle_id=:cid AND is_default", cid=cid).first()
            if not scheme or scheme.scale_max != cycle.scale:
                run(ctx, "UPDATE grading_schemes SET is_default=false WHERE cycle_id=:cid AND is_default", cid=cid)
                run(ctx, """INSERT INTO grading_schemes(establishment_id,cycle_id,name,scale_max,is_default)
                    VALUES (:e,:cid,:name,:scale,true)""", cid=cid, name=f"Sur {cycle.scale}", scale=cycle.scale)
        periods = run(ctx, """SELECT cycle_id,is_locked FROM academic_periods WHERE academic_year_id=:y
            AND (cycle_id=:cid OR cycle_id IS NULL)""", y=year, cid=cid).all()
        specific = [p for p in periods if p.cycle_id]
        if len(specific or periods) == cycle.periods:
            continue
        if any(p.is_locked for p in periods):
            raise HTTPException(409, "Périodes verrouillées.")
        run(ctx, "DELETE FROM academic_periods WHERE academic_year_id=:y AND cycle_id=:cid", y=year, cid=cid)
        kind, label = ("term", "Trimestre") if cycle.periods == 3 else ("semester", "Semestre")
        days = (data.end - data.start).days + 1
        for i in range(cycle.periods):
            run(ctx, """INSERT INTO academic_periods(establishment_id,academic_year_id,cycle_id,
                name,period_type,sequence_no,start_date,end_date) VALUES (:e,:y,:cid,:name,:kind,:n,:a,:b)""",
                y=year, cid=cid, name=f"{label} {i+1}", kind=kind, n=i+1,
                a=data.start + timedelta(days=days*i//cycle.periods),
                b=data.start + timedelta(days=days*(i+1)//cycle.periods-1))


@router.put("")
def save(data: Configuration, ctx: Direction):
    prefs = settings(ctx, lock=True)
    if data.revision != prefs.get("revision", 0):
        raise HTTPException(409, "Configuration modifiée ailleurs. Rechargez la page.")
    try:
        save_structure(ctx, data, read(ctx))
        run(ctx, """UPDATE establishments SET name=:name,city=:city,address=:address,phone=:phone,
            email=:email,updated_at=now() WHERE id=:e""", **data.model_dump(include={"name","city","address","phone","email"}))
        prefs = data.model_dump(include={"color","accent","white_label","motto","logo","language","modules"})
        prefs["revision"] = data.revision + 1
        run(ctx, """UPDATE establishment_settings SET matricule_pattern=:pattern,
            settings=jsonb_set(settings,'{configuration}',CAST(:prefs AS jsonb))
            WHERE establishment_id=:e""", pattern=data.pattern, prefs=json.dumps(prefs))
        run(ctx, """INSERT INTO audit_logs(establishment_id,user_id,action,entity_type,entity_id,after_data)
            VALUES (:e,:uid,'configuration_saved','establishment',:e,jsonb_build_object('revision',CAST(:rev AS int)))""",
            uid=ctx.user.id, rev=prefs["revision"])
        return read(ctx)
    except IntegrityError:
        raise HTTPException(409, "Conflit avec une année, un niveau ou une période déjà utilisée.") from None


class Ticket(Form):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")

    def digest(self):
        return hashlib.sha256(self.token.encode()).hexdigest()


@router.get("/login/{key}")
def login_identity(key: UUID, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with tenant_session(None) as session:
        data = session.scalar(text("SELECT login_identity(:key)"), {"key": key})
    if not data:
        raise HTTPException(404, "not_found")
    return dict(name=data["name"], **identity(data))


@router.post("/share")
def share(data: Preview, ctx: Direction, response: Response):
    from .bulletin import specimen
    ticket = Ticket(token=secrets.token_urlsafe(32))
    pdf = specimen(data.name, identity(data.model_dump()), data.hundred)
    run(ctx, """INSERT INTO demo_previews(establishment_id,digest,pdf)
        VALUES(:e,:digest,:pdf) ON CONFLICT(establishment_id) DO UPDATE SET
        digest=excluded.digest,pdf=excluded.pdf,expires=excluded.expires""",
        digest=ticket.digest(), pdf=pdf)
    response.headers["Cache-Control"] = "no-store"
    return {"token": ticket.token, "seconds": 180}


@router.post("/revoke", status_code=204)
def revoke(ticket: Ticket, ctx: Direction):
    run(ctx, "DELETE FROM demo_previews WHERE establishment_id=:e AND digest=:digest",
        digest=ticket.digest())


@router.post("/specimen")
def open_specimen(ticket: Ticket):
    with tenant_session(None) as session:
        pdf = session.scalar(text("SELECT read_specimen(:k)"), {"k": ticket.digest()})
    if not pdf:
        raise HTTPException(410, "expired")
    return Response(bytes(pdf), media_type="application/pdf", headers={
        "Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer",
        "Content-Disposition": 'inline; filename="SPECIMEN.pdf"'})
