"""Livraison mobile."""
from migrations.sqlfile import run_sql_file

revision = "0018"
down_revision = "0017"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("018_delivery.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
