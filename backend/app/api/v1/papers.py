"""Demandes administratives confidentielles."""

from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .communications import Parent, Source, validate, download
from .configuration import module_status
from .school import Ctx, Form, get, run, audit, require_roles

router = APIRouter(tags=["papers"])
Office = Annotated[Ctx, Depends(require_roles("direction", "secretariat"))]


class Request(Form):
    description: str = Field(min_length=2, max_length=600)


class Decision(Form):
    status: Literal["processing", "ready", "refused"]
    note: str = Field(default="", max_length=600)
    file: Source | None = None


@router.get("/family/papers")
def mine(ctx: Parent):
    return dict(
        children=run(ctx, "SELECT child_id FROM paper_children()").scalars().all(),
        rows=run(
            ctx,
            """SELECT id,student,description,created,status,note,updated,seen
            FROM family_papers() ORDER BY created DESC""",
        )
        .mappings()
        .all(),
    )


@router.post("/family/papers/{child}")
def ask(child: UUID, data: Request, ctx: Parent):
    key = run(
        ctx, "SELECT ask_paper(:child,:reason)", child=child, reason=data.description
    ).scalar_one()
    if not key:
        raise HTTPException(404, "not_found")
    return {"id": key}


@router.post("/family/papers/{item}/read")
def seen(item: UUID, ctx: Parent):
    if not run(ctx, "SELECT see_paper(:i)", i=item).scalar_one():
        raise HTTPException(404, "not_found")
    return {"ok": True}


@router.get("/family/papers/{item}/file")
def retrieve(item: UUID, ctx: Parent):
    return download(get(ctx, "SELECT * FROM family_paper_file(:i)", i=item))


@router.get("/papers")
def queue(ctx: Office):
    module_status("documents", ctx)
    return (
        run(
            ctx,
            """SELECT p.id,p.description,p.created,p.updated,p.status,p.note,p.seen,
        s.first_name,s.last_name,s.matricule,u.username
        FROM paper_requests p JOIN students s ON s.id=p.student JOIN users u ON u.id=p.requester
        WHERE p.establishment_id=:e ORDER BY (p.status='pending') DESC,p.created DESC""",
        )
        .mappings()
        .all()
    )


@router.post("/papers/{item}")
def decide(item: UUID, data: Decision, ctx: Office):
    module_status("documents", ctx)
    old = get(
        ctx,
        "SELECT status FROM paper_requests WHERE id=:i AND establishment_id=:e FOR UPDATE",
        i=item,
    )
    if old.status in ("ready", "refused") or old.status == data.status:
        raise HTTPException(409, "record_conflict")
    if (data.status == "ready") != bool(data.file) or (
        data.status == "refused" and not data.note
    ):
        raise HTTPException(422, "invalid_file")
    if data.file:
        raw, mime = validate(data.file)
        run(
            ctx,
            """INSERT INTO documents(establishment_id,owner_type,owner_id,original_name,storage_key,
            mime_type,size_bytes,content,uploaded_by) VALUES(:e,'paper',:i,:name,:key,:mime,:size,:data,:u)""",
            i=item,
            name=data.file.name,
            key=str(item),
            mime=mime,
            size=len(raw),
            data=raw,
            u=ctx.user.id,
        )
    run(
        ctx,
        """UPDATE paper_requests SET status=:state,note=:note,handled_by=:u,updated=now(),seen=NULL
        WHERE id=:i AND establishment_id=:e""",
        state=data.status,
        note=data.note,
        u=ctx.user.id,
        i=item,
    )
    audit(ctx, "paper." + data.status, item, {})
    return {"id": item}
