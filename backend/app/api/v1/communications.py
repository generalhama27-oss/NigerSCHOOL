"""Diffusion aux classes et correspondance avec un responsable légal."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field

from .attachments import Source, validate
from .configuration import module_status, settings
from .school import Ctx, Form, audit, get, require_roles, run

router = APIRouter(tags=["communications"])
Staff = Annotated[Ctx, Depends(require_roles("teacher", "direction"))]
Parent = Annotated[Ctx, Depends(require_roles("parent"))]
niamey = ZoneInfo("Africa/Niamey")


def today():
    return datetime.now(niamey).date()


class Post(Form):
    kind: Literal["homework", "test", "notice", "document", "message"]
    audience: Literal["class", "cycle", "school"] = "class"
    group: UUID
    lesson: UUID | None = None
    child: UUID | None = None
    guardian: UUID | None = None
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=3000)
    due: date | None = None
    file: Source | None = None


class Action(Form):
    reply: str | None = Field(default=None, min_length=1, max_length=3000)


def scope(ctx):
    return dict(u=ctx.user.id, admin="direction" in ctx.roles)


def modules(ctx):
    return sorted(
        set(settings(ctx).get("modules", [])) & {"assignments", "messages", "documents"}
    )


GROUPS = """SELECT c.id,c.name,y.end_date,y.start_date,l.cycle_id,cy.name AS cycle FROM school_classes c JOIN levels l ON l.id=c.level_id JOIN cycles cy ON cy.id=l.cycle_id JOIN academic_years y
 ON y.id=c.academic_year_id WHERE y.is_current AND c.establishment_id=:e AND c.status='active'
 AND (:admin OR teacher_teaches_class(:u,c.id))"""
CONTACTS = """SELECT en.class_id, s.id child,p.id guardian,
 concat(s.first_name,' ',s.last_name,' · ',s.matricule,' / ',p.first_name,' ',p.last_name) label
 FROM enrollments en JOIN students s ON s.id=en.student_id
 JOIN student_parents sp ON sp.student_id=s.id AND sp.is_legal_guardian
 JOIN parents p ON p.id=sp.parent_id AND p.status='active'
 WHERE en.establishment_id=:e AND en.status='active' AND coalesce(p.user_id,p.linked_user) IS NOT NULL"""
OWN = """SELECT v.* FROM dispatch_feed v WHERE v.school_id=:e AND v.author=:u
 AND (:admin OR teacher_teaches_class(:u,v.class_id))"""


@router.get("/communications")
def board(ctx: Staff):
    active = modules(ctx)
    if not active:
        raise HTTPException(403, "forbidden")
    groups = run(ctx, GROUPS + " ORDER BY c.name", **scope(ctx)).mappings().all()
    ids = [g.id for g in groups]
    contacts = (
        run(ctx, CONTACTS + " AND en.class_id=ANY(:ids) ORDER BY label", ids=ids)
        .mappings()
        .all()
        if ids and "messages" in active
        else []
    )
    lessons = (
        run(
            ctx,
            """SELECT a.id,a.class_id,s.name FROM teaching_assignments a
        JOIN subjects s ON s.id=a.subject_id JOIN teachers t ON t.id=a.teacher_id
        WHERE a.class_id=ANY(:ids) AND a.status='active' AND s.status='active'
        AND t.status='active' AND t.user_id=:u""",
            ids=ids,
            u=ctx.user.id,
        )
        .mappings()
        .all()
        if ids and "assignments" in active
        else []
    )
    return dict(
        director="direction" in ctx.roles,
        groups=groups,
        contacts=contacts,
        lessons=lessons,
        modules=active,
        rows=run(ctx, OWN + " ORDER BY published DESC,last_name", **scope(ctx))
        .mappings()
        .all(),
    )


@router.post("/communications")
def publish(data: Post, ctx: Staff):
    module = {
        "homework": "assignments",
        "test": "assignments",
        "document": "documents",
    }.get(data.kind, "messages")
    module_status(module, ctx)
    group = get(
        ctx, GROUPS + " AND c.id=:g FOR SHARE OF c,y", g=data.group, **scope(ctx)
    )
    if data.audience != "class":
        if "direction" not in ctx.roles or data.kind != "notice" or data.file:
            raise HTTPException(403, "forbidden")
        groups = (
            run(
                ctx,
                GROUPS + """ AND (:school OR l.cycle_id=:cycle)
            AND EXISTS(SELECT 1 FROM enrollments en WHERE en.class_id=c.id AND en.status='active')
            ORDER BY c.id FOR SHARE OF c,y""",
                **scope(ctx),
                school=data.audience == "school",
                cycle=group.cycle_id
            )
            .mappings()
            .all()
        )
        if not groups:
            raise HTTPException(409, "empty_class")
        batches = [
            publish(data.model_copy(update={"group": g.id, "audience": "class"}), ctx)
            for g in groups
        ]
        return dict(classes=len(batches), students=sum(b["students"] for b in batches))
    if data.kind == "document" and not data.file:
        raise HTTPException(422, "invalid_file")
    if data.file:
        module_status("documents", ctx)
        content, mime = validate(data.file)
    if data.kind != "message" and (data.child or data.guardian):
        raise HTTPException(422, "invalid_target")
    item = uuid4()
    args = dict(i=item, u=ctx.user.id, title=data.title, body=data.body)
    if data.kind in ("homework", "test"):
        if (
            not data.due
            or not max(today(), group.start_date) <= data.due <= group.end_date
        ):
            raise HTTPException(422, "invalid_due")
        get(
            ctx,
            """SELECT a.id FROM teaching_assignments a JOIN teachers t ON t.id=a.teacher_id
            JOIN subjects s ON s.id=a.subject_id WHERE a.id=:l AND a.class_id=:g AND t.user_id=:u
            AND a.status='active' AND t.status='active' AND s.status='active' FOR SHARE""",
            l=data.lesson,
            g=group.id,
            u=ctx.user.id,
        )
        run(
            ctx,
            """INSERT INTO assignments(id,establishment_id,teaching_assignment_id,title,instructions,published_at,due_at,is_test)
            VALUES(:i,:e,:l,:title,:body,now(),:due,:test)""",
            **args,
            l=data.lesson,
            test=data.kind == "test",
            due=datetime.combine(data.due, datetime.max.time(), niamey)
        )
    elif data.kind == "message":
        get(
            ctx,
            CONTACTS + " AND en.class_id=:g AND s.id=:s AND p.id=:p FOR SHARE",
            g=group.id,
            s=data.child,
            p=data.guardian,
        )
        run(
            ctx,
            """INSERT INTO messages(id,establishment_id,sender_id,subject,body)
            VALUES(:i,:e,:u,:title,:body)""",
            **args
        )
    else:
        run(
            ctx,
            """INSERT INTO announcements(id,establishment_id,created_by,title,body,audience_type,published_at)
            VALUES(:i,:e,:u,:title,:body,'class',now())""",
            **args
        )
        run(
            ctx,
            """INSERT INTO announcement_targets(establishment_id,announcement_id,class_id)
            VALUES(:e,:i,:g)""",
            i=item,
            g=group.id,
        )
    run(
        ctx,
        """INSERT INTO dispatches(id,establishment_id,author,class_id,module,homework,notice,message,guardian)
        VALUES(:i,:e,:u,:g,:m,:h,:n,:msg,:p)""",
        i=item,
        u=ctx.user.id,
        g=group.id,
        m=module,
        h=item if data.kind in ("homework", "test") else None,
        n=item if data.kind in ("notice", "document") else None,
        msg=item if data.kind == "message" else None,
        p=data.guardian,
    )
    sent = run(
        ctx,
        """INSERT INTO dispatch_students(establishment_id,dispatch,student)
        SELECT :e,:i,student_id FROM enrollments WHERE class_id=:g AND status='active'
        AND student_id=coalesce(CAST(:s AS uuid),student_id) RETURNING student""",
        i=item,
        g=group.id,
        s=data.child,
    ).all()
    if not sent:
        raise HTTPException(409, "empty_class")
    if data.file:
        run(
            ctx,
            """INSERT INTO documents(establishment_id,owner_type,owner_id,original_name,storage_key,
            mime_type,size_bytes,content,uploaded_by) VALUES(:e,'dispatch',:i,:name,:key,:mime,:size,:data,:u)""",
            i=item,
            name=data.file.name,
            key=str(item),
            mime=mime,
            size=len(content),
            data=content,
            u=ctx.user.id,
        )
    audit(ctx, "dispatch." + data.kind, item, {"students": len(sent)})
    return dict(id=item, students=len(sent))


@router.get("/family/communications")
def inbox(ctx: Parent):
    return (
        run(ctx, "SELECT * FROM family_feed() ORDER BY published DESC").mappings().all()
    )


@router.post("/family/communications/{item}/{child}")
def respond(item: UUID, child: UUID, data: Action, ctx: Parent):
    if not run(
        ctx, "SELECT family_action(:i,:s,:r)", i=item, s=child, r=data.reply
    ).scalar_one():
        raise HTTPException(404, "not_found")
    return {"ok": True}


@router.post("/communications/{item}/reply")
def reply(item: UUID, data: Action, ctx: Staff):
    get(ctx, OWN + " AND v.kind='message' AND v.id=:i", i=item, **scope(ctx))
    if not data.reply:
        raise HTTPException(422, "empty_reply")
    run(
        ctx,
        "INSERT INTO dispatch_replies(establishment_id,dispatch,author,body) VALUES(:e,:i,:u,:r)",
        i=item,
        u=ctx.user.id,
        r=data.reply,
    )
    return {"ok": True}


def download(row):
    return Response(
        bytes(row.content),
        media_type=row.mime_type,
        headers={
            "Content-Disposition": "attachment",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/family/communications/{item}/file")
def family_file(item: UUID, ctx: Parent):
    return download(get(ctx, "SELECT * FROM family_attachment(:i)", i=item))


@router.get("/communications/{item}/file")
def staff_file(item: UUID, ctx: Staff):
    get(ctx, OWN + " AND v.id=:i", i=item, **scope(ctx))
    return download(
        get(
            ctx,
            "SELECT content,mime_type FROM documents WHERE owner_id=:i AND owner_type='dispatch' AND establishment_id=:e",
            i=item,
        )
    )


@router.post("/family/communications/{item}/{child}/read")
def read_family(item: UUID, child: UUID, ctx: Parent):
    if not run(ctx, "SELECT family_read(:i,:s)", i=item, s=child).scalar_one():
        raise HTTPException(404, "not_found")
    return {"ok": True}


@router.post("/communications/{item}/read")
def read_staff(item: UUID, ctx: Staff):
    row = get(ctx, OWN + " AND v.id=:i AND v.kind='message'", i=item, **scope(ctx))
    run(
        ctx,
        """INSERT INTO dispatch_reads(dispatch,student,reader,establishment_id)
        VALUES(:i,:s,:u,:e) ON CONFLICT(dispatch,student,reader) DO UPDATE SET read_at=now()""",
        i=item,
        s=row.child_id,
        u=ctx.user.id,
    )
    return {"ok": True}
