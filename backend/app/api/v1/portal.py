"""Portail du personnel. Les droits sont relus en base à chaque requête."""
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError

from app.branding import identity
from app.api.v1.configuration import run, settings
from app.core.security import hash_password, temporary_password
from app.deps import Ctx, ctx_ready

router = APIRouter(prefix="/portal", tags=["portal"])
Role = Literal["cycle_manager", "teacher", "accountant", "secretariat", "supervisor"]
Permission = Literal["statistics", "directory"]
DEFAULT = {"cycle_manager": ["statistics"], "secretariat": ["statistics"], "teacher": [],
           "accountant": [], "supervisor": []}


def rights(ctx):
    if not ctx.is_staff:
        raise HTTPException(403, "staff_only")
    if "direction" in ctx.roles:
        result = {"statistics", "directory", "roles", "configuration"}
        if run(ctx, "SELECT 1 FROM portal_admins WHERE user_id=:u AND establishment_id=:e",
               u=ctx.user.id).scalar():
            result.add("manage")
        return result
    matrix = permissions(ctx)
    return {p for role in ctx.roles for p in matrix.get(role, []) if p in ("statistics", "directory")}


def permissions(ctx):
    return DEFAULT | run(ctx, """SELECT portal_permissions FROM establishment_settings
                              WHERE establishment_id=:e""").scalar_one()


def need(permission):
    def check(ctx: Ctx = Depends(ctx_ready)):
        if permission not in rights(ctx):
            raise HTTPException(403, "forbidden")
        return ctx
    return check


def audit(ctx, action, target, info):
    run(ctx, """INSERT INTO audit_logs(establishment_id,user_id,action,entity_type,entity_id,after_data)
        VALUES (:e,:u,:action,'portal',:target,CAST(:info AS jsonb))""",
        u=ctx.user.id, target=target, action=action, info=json.dumps(info))


@router.get("")
def dashboard(ctx: Ctx = Depends(ctx_ready)):
    allowed = rights(ctx)
    if ctx.roles & {"direction", "secretariat", "cycle_manager", "supervisor", "accountant", "teacher"}:
        allowed.add("school")
    if ctx.roles & {"direction", "teacher", "supervisor"}:
        allowed.add("teaching")
    if ctx.roles & {"direction","cycle_manager","teacher"}:
        allowed.add("results")
    prefs = settings(ctx)
    if ctx.roles & {"direction", "supervisor"} and "discipline" in prefs.get("modules", []):
        allowed.add("discipline")
    if ctx.roles & {"direction","teacher"} and set(prefs.get("modules", [])) & {"assignments","messages","documents"}:
        allowed.add("communications")
    if ctx.roles & {"direction", "secretariat"} and "documents" in prefs.get("modules", []):
        allowed.add("papers")
    if ctx.roles & {"direction", "accountant"} and "finance" in prefs.get("modules", []):
        allowed.add("finance")
    school = run(ctx, """SELECT name,code,city,(SELECT login_key FROM establishment_settings WHERE establishment_id=:e) login_key,(SELECT label FROM academic_years
        WHERE establishment_id=:e AND is_current) AS year FROM establishments WHERE id=:e""").mappings().one()
    result = dict(school=school, username=ctx.user.username, id=ctx.user.id, roles=sorted(ctx.roles),
                  permissions=sorted(allowed), language=ctx.user.preferred_language,
                  **identity(prefs), modules=prefs.get("modules", []))
    if "statistics" in allowed:
        result["cycles"] = run(ctx, """SELECT y.name, count(DISTINCT c.id) AS classes,
            count(e.student_id) AS students FROM cycles y
            LEFT JOIN levels l ON l.cycle_id=y.id
            LEFT JOIN school_classes c ON c.level_id=l.id AND c.status='active'
              AND c.academic_year_id IN (SELECT id FROM academic_years WHERE is_current)
            LEFT JOIN enrollments e ON e.class_id=c.id AND e.status='active'
            WHERE y.establishment_id=:e AND y.status='active'
            AND (:all_cycles OR reviews_cycle(:uid,y.id))
            GROUP BY y.id ORDER BY y.display_order""",all_cycles="cycle_manager" not in ctx.roles or "direction" in ctx.roles,uid=ctx.user.id).mappings().all()
        result["teachers"] = run(ctx, "SELECT count(*) FROM teachers WHERE establishment_id=:e AND status='active'").scalar()
    return result


@router.put("/language/{language}")
def language(language: Literal["fr", "ha", "en"], ctx: Ctx = Depends(ctx_ready)):
    rights(ctx)
    ctx.user.preferred_language = language
    return {"language": language}


@router.get("/users")
def directory(ctx: Ctx = Depends(need("directory"))):
    return run(ctx, """SELECT u.id, u.username, u.is_active,
        array_agg(r.code ORDER BY r.code) AS roles FROM users u
        JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id
        WHERE u.establishment_id=:e AND r.scope='establishment'
        GROUP BY u.id ORDER BY u.username""").mappings().all()


class NewUser(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{2,79}$")
    role: Role


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role
    active: bool


def assign(ctx, uid, role):
    run(ctx, """INSERT INTO user_roles(user_id,role_id,establishment_id)
        SELECT :uid,id,:e FROM roles WHERE code=:role AND scope='establishment'""", uid=uid, role=role)


@router.post("/users", status_code=201)
def create(body: NewUser, ctx: Ctx = Depends(need("manage"))):
    password = temporary_password()
    try:
        uid = run(ctx, """INSERT INTO users(establishment_id,username,password_hash,must_change_password)
            VALUES (:e,:name,:pw,true) RETURNING id""", name=body.username, pw=hash_password(password)).scalar_one()
    except IntegrityError:
        raise HTTPException(409, "username_unavailable") from None
    assign(ctx, uid, body.role)
    audit(ctx, "user_created", uid, body.model_dump())
    return {"id": uid, "temporary_password": password}


@router.put("/users/{uid}")
def edit(uid: UUID, body: Edit, ctx: Ctx = Depends(need("manage"))):
    if not run(ctx, "SELECT id FROM users WHERE id=:uid AND establishment_id=:e FOR UPDATE", uid=uid).scalar():
        raise HTTPException(404, "not_found")
    roles = run(ctx, """SELECT r.code FROM user_roles ur JOIN roles r ON r.id=ur.role_id
                       WHERE ur.user_id=:uid""", uid=uid).scalars().all()
    if uid == ctx.user.id or len(roles) != 1 or roles[0] not in DEFAULT:
        raise HTTPException(403, "protected_account")
    if roles[0] != body.role:
        run(ctx, "DELETE FROM user_roles WHERE user_id=:uid", uid=uid)
        assign(ctx, uid, body.role)
    run(ctx, "UPDATE users SET is_active=:active WHERE id=:uid", uid=uid, active=body.active)
    run(ctx, "UPDATE refresh_tokens SET revoked_at=now() WHERE user_id=:uid AND revoked_at IS NULL", uid=uid)
    audit(ctx, "user_updated", uid, body.model_dump())
    return body


@router.get("/roles")
def matrix(ctx: Ctx = Depends(need("roles"))):
    return permissions(ctx)


class Grants(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permissions: set[Permission]


@router.put("/roles/{role}")
def grant(role: Role, body: Grants, ctx: Ctx = Depends(need("manage"))):
    values = sorted(body.permissions)
    run(ctx, """UPDATE establishment_settings SET portal_permissions=portal_permissions || CAST(:patch AS jsonb)
        WHERE establishment_id=:e""", patch=json.dumps({role: values}))
    audit(ctx, "role_changed", ctx.user.establishment_id, {role: values})
    return permissions(ctx)
