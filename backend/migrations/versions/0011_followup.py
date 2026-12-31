"""Dossiers du personnel et notifications de présence."""
from alembic import op
from migrations.sqlfile import run_sql_file

revision = "0011"
down_revision = "0010"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("011_followup.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
