"""La direction ne peut modifier que les champs publics de sa propre école."""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = depends_on = None


def upgrade():
    op.execute("GRANT UPDATE(name, city, address, phone, email, updated_at) ON establishments TO ns_app")


def downgrade():
    op.execute("REVOKE UPDATE(name, city, address, phone, email, updated_at) ON establishments FROM ns_app")
