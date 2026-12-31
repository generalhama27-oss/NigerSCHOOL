"""Personnel et appels."""
from alembic import op
from migrations.sqlfile import run_sql_file

revision = "0010"
down_revision = "0009"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("010_teaching.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
