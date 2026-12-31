"""Corrections d'integrite, competences, finance, isolation"""
from migrations.sqlfile import run_sql_file

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("002_corrections.sql")


def downgrade() -> None:
    raise NotImplementedError("Pas de retour arrière : restaurer la sauvegarde.")
