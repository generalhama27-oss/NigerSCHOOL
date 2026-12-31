"""Decisions de la relecture du 18/12/2026"""
from migrations.sqlfile import run_sql_file

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("003_decisions_relecture.sql")


def downgrade() -> None:
    raise NotImplementedError("Pas de retour arrière : restaurer la sauvegarde.")
