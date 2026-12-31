"""V2.1 D7/D8 et protection contre la réutilisation des codes."""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = depends_on = None


def upgrade():
    op.execute("ALTER TABLE user_mfa ADD COLUMN last_totp_step bigint")
    op.execute("ALTER TABLE establishment_settings ADD COLUMN infirmary_enabled boolean NOT NULL DEFAULT false")
    op.execute("""CREATE TABLE assignments (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        establishment_id uuid NOT NULL REFERENCES establishments(id),
        teaching_assignment_id uuid NOT NULL,
        title varchar(180) NOT NULL CHECK (btrim(title) <> ''),
        instructions text, published_at timestamptz, due_at timestamptz, attachment_path text,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(id, establishment_id),
        FOREIGN KEY (teaching_assignment_id, establishment_id)
          REFERENCES teaching_assignments(id, establishment_id))""")
    op.execute("""CREATE TABLE assignment_completions (
        establishment_id uuid NOT NULL REFERENCES establishments(id),
        assignment_id uuid NOT NULL, student_id uuid NOT NULL,
        completed_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (assignment_id,student_id),
        FOREIGN KEY (assignment_id,establishment_id) REFERENCES assignments(id,establishment_id),
        FOREIGN KEY (student_id,establishment_id) REFERENCES students(id,establishment_id))""")
    for table in ("assignments", "assignment_completions"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY p_tenant ON {table} USING (establishment_id=tenant()) WITH CHECK (establishment_id=tenant())")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO ns_app")


def downgrade():
    raise NotImplementedError("Restaurer la sauvegarde.")
