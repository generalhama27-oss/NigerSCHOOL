"""Suivi disciplinaire."""
from migrations.sqlfile import run_sql_file

revision = "0019"
down_revision = "0018"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("019_discipline.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
