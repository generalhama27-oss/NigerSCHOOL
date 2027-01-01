"""Calendrier, lectures et demandes de documents."""
from migrations.sqlfile import run_sql_file

revision = "0016"
down_revision = "0015"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("016_followup.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
