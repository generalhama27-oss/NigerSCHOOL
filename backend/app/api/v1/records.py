import hashlib
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy.exc import IntegrityError

from app.api.v1.configuration import run
from app.api.v1.portal import audit, assign
from app.api.v1.school import Form, Write, detail, get
from app.core.security import hash_password, temporary_password
from app.deps import Ctx, require_roles

router = APIRouter(tags=["records"])


class Code(Form):
    code: str = Field(min_length=12, max_length=100)


class Login(Form):
    username: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{2,79}$")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def unlinked(ctx, pid):
    row = get(
        ctx,
        """SELECT user_id,linked_user FROM parents WHERE id=:p
        AND establishment_id=:e AND status='active' FOR UPDATE""",
        p=pid,
    )
    if row.user_id or row.linked_user:
        raise HTTPException(409, "already_linked")


@router.post("/parents/{pid}/account")
def create_parent(pid: UUID, data: Login, ctx: Write):
    unlinked(ctx, pid)
    password = temporary_password()
    try:
        uid = run(
            ctx,
            """INSERT INTO users(establishment_id,username,password_hash,must_change_password)
            VALUES (:e,:name,:pw,true) RETURNING id""",
            name=data.username,
            pw=hash_password(password),
        ).scalar_one()
    except IntegrityError:
        raise HTTPException(409, "username_unavailable") from None
    assign(ctx, uid, "parent")
    run(
        ctx,
        "UPDATE parents SET user_id=:u,invite_digest=NULL,invite_until=NULL WHERE id=:p",
        u=uid,
        p=pid,
    )
    audit(ctx, "parent_account", pid, {})
    return {"temporary_password": password}


@router.post("/parents/{pid}/invite")
def invite(pid: UUID, ctx: Write):
    unlinked(ctx, pid)
    code = secrets.token_urlsafe(24)
    run(
        ctx,
        """UPDATE parents SET invite_digest=:d,invite_until=now()+interval '24 hours'
        WHERE id=:p""",
        p=pid,
        d=digest(code),
    )
    audit(ctx, "invited", pid, {})
    return {"code": code}


@router.delete("/parents/{pid}/invite")
def revoke(pid: UUID, ctx: Write):
    get(
        ctx,
        """UPDATE parents SET invite_digest=NULL,invite_until=NULL,linked_user=NULL
        WHERE id=:p AND establishment_id=:e RETURNING id""",
        p=pid,
    )
    audit(ctx, "link_revoked", pid, {})
    return {"ok": True}


@router.get("/family")
def family(ctx: Ctx = Depends(require_roles("parent"))):
    return run(ctx, "SELECT f.*,family_identity(f.school_id) AS brand FROM family_roster() f").mappings().all()


@router.post("/family")
def claim(data: Code, ctx: Ctx = Depends(require_roles("parent"))):
    try:
        success = run(ctx, "SELECT family_claim(:d)", d=digest(data.code)).scalar()
    except IntegrityError:
        raise HTTPException(409, "already_linked") from None
    if not success:
        raise HTTPException(409, "invalid_link")
    return family(ctx)


class Move(Form):
    enrollment_id: UUID
    reason: str = Field(min_length=3, max_length=300)
    class_id: UUID | None = None
    destination: str | None = Field(default=None, min_length=1, max_length=30)


@router.post("/students/{sid}/transfer")
def transfer(sid: UUID, data: Move, ctx: Write):
    if bool(data.class_id) == bool(data.destination):
        raise HTTPException(422, "invalid_transfer")
    source = get(
        ctx,
        """SELECT e.* FROM enrollments e JOIN academic_years y ON y.id=e.academic_year_id
        WHERE e.id=:id AND e.establishment_id=:e AND e.student_id=:s AND e.status='active'
        AND y.status='active' FOR UPDATE OF e FOR SHARE OF y""",
        id=data.enrollment_id,
        s=sid,
    )
    if data.destination:
        if (
            run(ctx, "SELECT code FROM establishments WHERE id=:e").scalar()
            == data.destination
        ):
            raise HTTPException(409, "invalid_transfer")
        code = secrets.token_urlsafe(24)
        run(
            ctx,
            """UPDATE enrollments SET transfer_digest=:d,transfer_until=now()+interval '7 days',
            destination=:dest,move_reason=:reason WHERE id=:id""",
            d=digest(code),
            dest=data.destination,
            reason=data.reason,
            id=source.id,
        )
        audit(ctx, "transfer_issued", sid, {"destination": data.destination})
        return {"code": code}
    if source.class_id == data.class_id:
        raise HTTPException(409, "invalid_transfer")
    dest = get(
        ctx,
        """SELECT capacity FROM school_classes WHERE id=:c AND establishment_id=:e
        AND academic_year_id=:y AND status='active' FOR UPDATE""",
        c=data.class_id,
        y=source.academic_year_id,
    )
    if (
        dest.capacity is not None
        and run(
            ctx,
            """SELECT count(*) FROM enrollments
        WHERE class_id=:c AND status IN ('active','pending')""",
            c=data.class_id,
        ).scalar()
        >= dest.capacity
    ):
        raise HTTPException(409, "class_full")
    run(
        ctx,
        """UPDATE enrollments SET status='transferred',move_reason=:reason,transfer_digest=NULL,
        destination=NULL,transfer_until=NULL WHERE id=:id""",
        reason=data.reason,
        id=source.id,
    )
    run(
        ctx,
        """INSERT INTO enrollments(establishment_id,student_id,academic_year_id,class_id,status)
        VALUES(:e,:s,:y,:c,'active')""",
        s=sid,
        y=source.academic_year_id,
        c=data.class_id,
    )
    audit(
        ctx,
        "class_changed",
        sid,
        {"from": str(source.class_id), "to": str(data.class_id)},
    )
    return detail(sid, ctx)


@router.post("/students/{sid}/receive")
def receive(sid: UUID, data: Code, ctx: Write):
    if not run(
        ctx, "SELECT receive_transfer(:d,:s)", d=digest(data.code), s=sid
    ).scalar():
        raise HTTPException(409, "invalid_link")
    audit(ctx, "transfer_received", sid, {})
    return detail(sid, ctx)


class Close(Form):
    year: str


@router.post("/school-years/advance")
def advance(data: Close, ctx: Ctx = Depends(require_roles("direction"))):
    get(
        ctx,
        "SELECT establishment_id FROM establishment_settings WHERE establishment_id=:e FOR UPDATE",
    )
    old = get(
        ctx,
        "SELECT * FROM academic_years WHERE establishment_id=:e AND is_current FOR UPDATE",
    )
    new = get(
        ctx,
        """SELECT * FROM academic_years WHERE establishment_id=:e AND start_date>:end
        AND status='active' ORDER BY start_date LIMIT 1 FOR UPDATE""",
        end=old.end_date,
    )
    if (
        new.label != data.year
        or not run(
            ctx,
            """SELECT 1 FROM enrollments WHERE academic_year_id=:y
        AND status='active' LIMIT 1""",
            y=new.id,
        ).first()
    ):
        raise HTTPException(409, "year_not_ready")
    if run(
        ctx,
        "SELECT 1 FROM enrollments WHERE academic_year_id=:y AND status='pending'",
        y=old.id,
    ).first():
        raise HTTPException(409, "year_not_ready")
    if not run(
        ctx, "SELECT 1 FROM academic_periods WHERE academic_year_id=:y", y=new.id
    ).first():
        run(
            ctx,
            """INSERT INTO academic_periods(establishment_id,academic_year_id,cycle_id,name,
            period_type,sequence_no,start_date,end_date)
            SELECT :e,:new,cycle_id,name,period_type,sequence_no,
             CAST(:start AS date)+((start_date-CAST(:oldstart AS date))*:days/:span),
             CAST(:start AS date)+((end_date-CAST(:oldstart AS date)+1)*:days/:span)-1
             FROM academic_periods WHERE academic_year_id=:old""",
            new=new.id,
            old=old.id,
            start=new.start_date,
            oldstart=old.start_date,
            days=(new.end_date - new.start_date).days + 1,
            span=(old.end_date - old.start_date).days + 1,
        )
    run(
        ctx,
        "UPDATE academic_periods SET is_locked=true WHERE academic_year_id=:y",
        y=old.id,
    )
    run(
        ctx,
        "UPDATE enrollments SET status='completed',transfer_digest=NULL WHERE academic_year_id=:y AND status='active'",
        y=old.id,
    )
    run(
        ctx,
        "UPDATE academic_years SET is_current=false,status='archived' WHERE id=:y",
        y=old.id,
    )
    run(ctx, "UPDATE academic_years SET is_current=true WHERE id=:y", y=new.id)
    audit(ctx, "year_closed", old.id, {"next": new.label})
    return {"year": new.label}


@router.get("/family/alerts")
def alerts(ctx: Ctx = Depends(require_roles("parent"))):
    return run(ctx, "SELECT * FROM family_alerts()").mappings().all()


@router.post("/family/alerts/{aid}/read")
def read_alert(aid: UUID,ctx: Ctx = Depends(require_roles("parent"))):
    if not run(ctx,"SELECT read_family_alert(:id)",id=aid).scalar():
        raise HTTPException(404,"not_found")
    return {"ok":True}


@router.get("/family/snapshot")
def snapshot(response: Response, ctx: Ctx = Depends(require_roles("parent"))):
    """Une seule lecture PostgreSQL pour toutes les affiliations encore autorisées."""
    response.headers["Cache-Control"] = "private, no-store"
    return run(ctx, """
        SELECT jsonb_build_object('schema',1,'account',:uid,'synced',statement_timestamp(),
          'brands',coalesce((SELECT jsonb_object_agg(school_id,family_identity(school_id))
            FROM (SELECT DISTINCT school_id FROM family_roster()) schools),'{}'),
          'children', coalesce((SELECT jsonb_agg(to_jsonb(c) ORDER BY school_name,last_name,first_name)
            FROM family_roster() c),'[]'),
          'alerts',coalesce((SELECT jsonb_agg(to_jsonb(a) ORDER BY day DESC) FROM family_alerts() a),'[]'),
          'reports',coalesce((SELECT jsonb_agg(to_jsonb(r) ORDER BY school_year DESC,version DESC)
            FROM family_marks() r),'[]'),
          'bills',coalesce((SELECT jsonb_agg(to_jsonb(b) ORDER BY due_date) FROM
            (SELECT id,school_id,child_id,label,due_date,total_amount,balance,invoice_number,receipts
             FROM family_billing()) b),'[]'),
          'posts',coalesce((SELECT jsonb_agg(to_jsonb(p) ORDER BY published DESC) FROM
            (SELECT id,school_id,child_id,kind,title,body,published,due_at,completed_at,
                    subject,filename,read_at,staff_reply,staff_read,replies FROM family_feed()) p),'[]'),
          'paper_children',coalesce((SELECT jsonb_agg(child_id) FROM paper_children()),'[]'),
          'papers',coalesce((SELECT jsonb_agg(to_jsonb(d) ORDER BY created DESC) FROM
            (SELECT id,establishment_id school_id,student child_id,description,created,status,note,updated,seen
             FROM family_papers()) d),'[]'))
    """,uid=ctx.user.id).scalar_one()


class Deferred(Form):
    id: UUID
    path: str = Field(max_length=150)
    body: dict[str, str]


@router.post("/family/outbox")
def deliver(data: Deferred, ctx: Ctx = Depends(require_roles("parent"))):
    """Réserver et appliquer dans la même transaction, y compris après perte de réponse."""
    import json
    from pydantic import ValidationError
    from . import communications as posts, papers

    fingerprint = digest(json.dumps(data.model_dump(mode="json"), sort_keys=True))
    params = dict(u=ctx.user.id, a=data.id)
    inserted = run(ctx, """INSERT INTO mobile_actions VALUES (:u,:a,:f)
        ON CONFLICT DO NOTHING RETURNING action""", **params, f=fingerprint).scalar()
    if not inserted:
        if run(ctx, """SELECT fingerprint FROM mobile_actions
                WHERE parent=:u AND action=:a""", **params).scalar() != fingerprint:
            raise HTTPException(409, "action_conflict")
        return {"ok": True}
    try:
        match data.path.split("/"):
            case ["family", "communications", item, child]:
                posts.respond(UUID(item), UUID(child), posts.Action(**data.body), ctx)
            case ["family", "communications", item, child, "read"] if not data.body:
                posts.read_family(UUID(item), UUID(child), ctx)
            case ["family", "alerts", item, "read"] if not data.body:
                read_alert(UUID(item), ctx)
            case ["family", "papers", item, "read"] if not data.body:
                papers.seen(UUID(item), ctx)
            case ["family", "papers", child]:
                papers.ask(UUID(child), papers.Request(**data.body), ctx)
            case _:
                raise HTTPException(422, "unknown_action")
    except HTTPException as error:
        if error.status_code == 404:
            raise HTTPException(410, "target_unavailable") from None
        raise
    except (ValueError, ValidationError):
        raise HTTPException(422, "invalid_action") from None
    return {"ok": True}


class Device(Form):
    token: str = Field(min_length=30, max_length=4096)


@router.post("/family/device")
def register(data: Device, ctx: Ctx = Depends(require_roles("parent"))):
    from app.core.security import encrypt_secret
    from app.push import stamp

    run(ctx, """INSERT INTO mobile_devices(establishment_id,parent,device,encrypted_token,stamp)
        VALUES(:e,:u,:d,:t,:s) ON CONFLICT(parent,device) DO UPDATE
        SET expires=excluded.expires,stamp=excluded.stamp""", u=ctx.user.id,
        d=digest(data.token), t=encrypt_secret(data.token), s=stamp(snapshot(Response(), ctx)))
    return {"ok": True}
