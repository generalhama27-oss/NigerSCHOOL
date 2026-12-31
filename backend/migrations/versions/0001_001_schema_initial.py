"""Schema initial (script d'origine)"""
from migrations.sqlfile import run_sql_file

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("001_schema_initial.sql")


def downgrade() -> None:
    raise NotImplementedError("Pas de retour arrière : restaurer la sauvegarde.")
