import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, text, update

from app.core.security import hash_password, temporary_password
from app.db.models import RefreshToken, User
from app.deps import Ctx, require_roles, load_roles
from app.schemas import TemporaryPasswordOut

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/{user_id}/reset-password", response_model=TemporaryPasswordOut)
def reset_password(user_id: uuid.UUID, ctx: Ctx = Depends(require_roles("secretariat", "direction"))) -> TemporaryPasswordOut:
    """Réinitialisation par un tiers : mot de passe provisoire à changer à la première connexion, trace au journal (déclencheur)."""
    if user_id == ctx.user.id:
        raise HTTPException(400, "use_change_password")
    target = ctx.session.get(User, user_id)  # un utilisateur d'un autre établissement est invisible
    if target is None:
        raise HTTPException(404, "not_found")
    if "direction" in load_roles(ctx.session, user_id):
        raise HTTPException(403, "protected_account")
    if "direction" not in ctx.roles:  # le secrétariat ne gère que les comptes élèves
        is_student = ctx.session.execute(text("SELECT 1 FROM students WHERE user_id = :u"), {"u": user_id}).first()
        if not is_student:
            raise HTTPException(403, "forbidden")
    temp = temporary_password()
    target.password_hash = hash_password(temp)
    ctx.session.flush()
    ctx.session.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=func.now()))
    return TemporaryPasswordOut(temporary_password=temp)
