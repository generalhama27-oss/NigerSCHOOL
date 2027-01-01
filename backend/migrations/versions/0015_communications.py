"""Communications école et famille."""
from migrations.sqlfile import run_sql_file

revision = "0015"
down_revision = "0014"
branch_labels = depends_on = None


def upgrade():
    run_sql_file("015_communications.sql")


def downgrade():
    raise NotImplementedError("Restaurer une sauvegarde.")
