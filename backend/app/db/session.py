import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@contextmanager
def tenant_session(establishment_id: uuid.UUID | None, user_id: uuid.UUID | None = None) -> Iterator[Session]:
    """Une transaction dont l'isolation par établissement est fixée (valable jusqu'à la fin de la transaction).

    Sans établissement, la base ne laisse voir aucune donnée métier.
    """
    with Session(get_engine()) as session:
        with session.begin():
            session.execute(text("SELECT set_config('app.establishment_id', :e, true), set_config('app.user_id', :u, true)"),
                            {"e": str(establishment_id or ""), "u": str(user_id or "")})
            yield session
