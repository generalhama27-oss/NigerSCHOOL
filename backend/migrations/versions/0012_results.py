"""Évaluations et bulletins périodiques."""
from alembic import op
from migrations.sqlfile import run_sql_file

revision = "0012"
down_revision = "0011"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("012_results.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
