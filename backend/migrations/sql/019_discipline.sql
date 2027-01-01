ALTER TABLE disciplinary_records ADD COLUMN closed_by uuid REFERENCES users(id),
  ADD COLUMN closed_at timestamptz;
CREATE INDEX discipline_history ON disciplinary_records(establishment_id,incident_at DESC);
REVOKE DELETE ON disciplinary_records FROM ns_app;
