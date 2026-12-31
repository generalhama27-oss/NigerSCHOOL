"""Délégation nominative et droits par établissement."""
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE portal_admins (
        user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        establishment_id uuid NOT NULL REFERENCES establishments(id))""")
    op.execute("ALTER TABLE portal_admins ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY p_tenant ON portal_admins USING(establishment_id=tenant())")
    op.execute("REVOKE ALL ON portal_admins FROM ns_app")
    op.execute("GRANT SELECT ON portal_admins TO ns_app")
    op.execute("""ALTER TABLE establishment_settings ADD COLUMN portal_permissions
        jsonb NOT NULL DEFAULT '{}'""")
    op.execute("""INSERT INTO portal_admins SELECT u.id,e.id FROM users u JOIN establishments e
        ON e.id=u.establishment_id JOIN establishment_settings s ON s.establishment_id=e.id
        WHERE s.settings->>'demo_accounts'='true' AND e.code IN ('DEMO-A','DEMO-B')
        AND u.username=lower(e.code)||'.direction'""")


def downgrade():
    op.execute("DROP TABLE portal_admins")
    op.execute("ALTER TABLE establishment_settings DROP COLUMN portal_permissions")
