"""Échéances, caisse et soldes familiaux."""
from alembic import op
from migrations.sqlfile import run_sql_file

revision = "0014"
down_revision = "0013"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("014_billing.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
