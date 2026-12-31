from fastapi import APIRouter, Depends

from app.db.models import UserMfa
from app.deps import Ctx, ctx_ready
from app.schemas import MeOut

router = APIRouter(tags=["me"])


@router.get("/me", response_model=MeOut)
def me(ctx: Ctx = Depends(ctx_ready)) -> MeOut:
    mfa = ctx.session.get(UserMfa, ctx.user.id)
    return MeOut(id=ctx.user.id, username=ctx.user.username, establishment_id=ctx.user.establishment_id,
                 roles=sorted(ctx.roles), preferred_language=ctx.user.preferred_language,
                 mfa_enabled=bool(mfa and mfa.enabled_at))
