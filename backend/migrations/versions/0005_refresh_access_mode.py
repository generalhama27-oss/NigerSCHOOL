"""Mode d'accès (local ou distant) mémorisé avec chaque jeton de renouvellement."""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE refresh_tokens ADD COLUMN access_mode varchar(6) NOT NULL DEFAULT 'local' "
               "CHECK (access_mode IN ('local','remote'))")


def downgrade() -> None:
    raise NotImplementedError("Pas de retour arrière : restaurer la sauvegarde.")
