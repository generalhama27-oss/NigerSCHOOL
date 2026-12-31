"""Dossiers scolaires, accès familiaux et transferts."""
from alembic import op
from migrations.sqlfile import run_sql_file

revision = "0009"
down_revision = "0008"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("009_school.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
