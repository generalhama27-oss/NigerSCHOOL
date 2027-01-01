"""Dernière étape facultative, lancée par scripts/recette.sh sur les seules données de test."""
import os
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import text


@pytest.mark.skipif(not os.getenv("NS_DRILL_SOURCE"), reason="exercice Docker isolé uniquement")
def test_export(owner):
    work = Path(os.environ["NS_DRILL_DIR"])
    with owner.connect() as db:
        name = db.scalar(text("SELECT current_database()"))
    assert name.startswith("ns_test_")
    source = os.environ["NS_DRILL_SOURCE"]
    subprocess.run(["bash", "../scripts/export-drill.sh", source, name, str(work)], check=True)
