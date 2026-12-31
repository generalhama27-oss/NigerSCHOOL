"""Exécute un script SQL du dossier migrations/sql dans la transaction Alembic."""
from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).parent / "sql"


def run_sql_file(name: str) -> None:
    lines = (SQL_DIR / name).read_text(encoding="utf-8").splitlines()
    # La transaction est gérée par Alembic : on retire BEGIN et COMMIT du script.
    script = "\n".join(l for l in lines if l.strip().upper() not in ("BEGIN;", "COMMIT;"))
    raw = op.get_bind().connection.cursor()
    raw.execute(script)
