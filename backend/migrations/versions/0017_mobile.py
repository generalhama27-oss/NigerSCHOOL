"""Résultats publiés pour la consultation parentale."""
from migrations.sqlfile import run_sql_file

revision = "0017"
down_revision = "0016"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("017_mobile.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
