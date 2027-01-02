"""Identité des établissements liés aux parents."""
from migrations.sqlfile import run_sql_file

revision = "0020"
down_revision = "0019"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("020_identity.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
