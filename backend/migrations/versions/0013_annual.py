"""Périmètres pédagogiques et bilans annuels."""
from alembic import op
from migrations.sqlfile import run_sql_file

revision = "0013"
down_revision = "0012"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("013_annual.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
