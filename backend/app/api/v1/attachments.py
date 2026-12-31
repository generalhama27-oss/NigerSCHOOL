from io import BytesIO
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image, ImageOps
from pydantic import Field
from pypdf import PdfReader

from .files import Upload
from .school import Ctx, audit, get, run, require_roles

router = APIRouter(prefix="/teaching/documents", tags=["teaching"])
Kind = Literal["teacher", "staff", "attendance"]
Review = Annotated[Ctx, Depends(require_roles("direction", "supervisor"))]


class Source(Upload):
    name: str = Field(min_length=1, max_length=180, pattern=r"^[^/\\\x00-\x1f]+$")


def check(ctx, kind, owner, write=False):
    if kind == "attendance":
        row = get(
            ctx,
            """SELECT r.status,y.is_current FROM attendance_records r
            JOIN school_classes c ON c.id=r.class_id JOIN academic_years y ON y.id=c.academic_year_id
            WHERE r.id=:id AND r.establishment_id=:e FOR SHARE OF r,y""",
            id=owner,
        )
        if write and (not row.is_current or row.status == "present"):
            raise HTTPException(409, "record_conflict")
    else:
        if "direction" not in ctx.roles:
            raise HTTPException(403, "forbidden")
        table = "teachers" if kind == "teacher" else "staff"
        get(
            ctx,
            f"SELECT id FROM {table} WHERE id=:id AND establishment_id=:e FOR SHARE",
            id=owner,
        )


def validate(data):
    stream = data.stream()
    if stream.getbuffer().nbytes > 4194304:
        raise HTTPException(422, "invalid_file")
    try:
        ext = data.name.lower().split(".")[-1]
        if ext == "pdf":
            reader = PdfReader(stream, strict=True)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
                raise ValueError
            return stream.getvalue(), "application/pdf"
        with Image.open(stream, formats=["PNG", "JPEG"]) as image:
            fmt = image.format
            if image.width * image.height > 12000000 or ext not in (
                ["png"] if fmt == "PNG" else ["jpg", "jpeg"]
            ):
                raise ValueError
            out = BytesIO()
            img = ImageOps.exif_transpose(image).convert("RGB")
            img.info.clear()
            img.save(out, fmt, quality=90)
            if out.tell() > 10485760:
                raise ValueError
            return out.getvalue(), Image.MIME[fmt]
    except Exception:
        raise HTTPException(422, "invalid_file") from None


@router.get("/{kind}/{owner}")
def documents(kind: Kind, owner: UUID, ctx: Review):
    check(ctx, kind, owner)
    return (
        run(
            ctx,
            """SELECT id,original_name AS name,size_bytes FROM documents
        WHERE establishment_id=:e AND owner_id=:id AND owner_type=:kind AND content IS NOT NULL ORDER BY created_at DESC""",
            id=owner,
            kind=kind,
        )
        .mappings()
        .all()
    )


@router.post("/{kind}/{owner}")
def attach(kind: Kind, owner: UUID, data: Source, ctx: Review):
    check(ctx, kind, owner, True)
    content, mime = validate(data)
    did = run(
        ctx,
        """INSERT INTO documents(establishment_id,owner_type,owner_id,original_name,storage_key,
        mime_type,size_bytes,uploaded_by,content) VALUES(:e,:kind,:owner,:name,:key,:mime,:size,:uid,:content) RETURNING id""",
        kind=kind,
        owner=owner,
        name=data.name,
        key=str(uuid4()),
        mime=mime,
        size=len(content),
        uid=ctx.user.id,
        content=content,
    ).scalar_one()
    audit(ctx, "attached", did, {"owner": str(owner), "type": kind})
    return {"id": did}


@router.get("/{kind}/{owner}/{did}")
def download(kind: Kind, owner: UUID, did: UUID, ctx: Review):
    check(ctx, kind, owner)
    row = get(
        ctx,
        """SELECT content,mime_type FROM documents WHERE id=:id AND establishment_id=:e
        AND owner_type=:kind AND owner_id=:owner AND content IS NOT NULL""",
        id=did,
        owner=owner,
        kind=kind,
    )
    audit(ctx, "document_downloaded", did, {})
    return Response(
        row.content,
        media_type=row.mime_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": "attachment",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{kind}/{owner}/{did}")
def discard(kind: Kind, owner: UUID, did: UUID, ctx: Review):
    check(ctx, kind, owner)
    if kind == "attendance":
        get(
            ctx,
            """SELECT r.id FROM attendance_records r JOIN school_classes c ON c.id=r.class_id
            JOIN academic_years y ON y.id=c.academic_year_id WHERE r.id=:id AND y.is_current""",
            id=owner,
        )
    get(
        ctx,
        """DELETE FROM documents WHERE id=:id AND establishment_id=:e AND owner_type=:kind
        AND owner_id=:owner AND content IS NOT NULL RETURNING id""",
        id=did,
        owner=owner,
        kind=kind,
    )
    audit(ctx, "document_removed", did, {})
    return {"ok": True}
