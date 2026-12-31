"""Compte de connexion de l'API (ns_api), membre de ns_app : ni propriétaire ni superutilisateur."""
import os

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    password = os.environ["NS_API_PASSWORD"]
    conn = op.get_bind()
    quoted = conn.execute(sa.text("SELECT quote_literal(:p)"), {"p": password}).scalar()
    exists = conn.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname='ns_api'")).scalar()
    verb = "ALTER" if exists else "CREATE"
    op.execute(f"{verb} ROLE ns_api LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {quoted}")
    op.execute("GRANT ns_app TO ns_api")


def downgrade() -> None:
    raise NotImplementedError("Pas de retour arrière : restaurer la sauvegarde.")
