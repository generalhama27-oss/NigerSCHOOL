"""Connexion et spécimens temporaires."""
from migrations.sqlfile import run_sql_file

revision = "0021"
down_revision = "0020"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("021_demo.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
