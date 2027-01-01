CREATE TABLE mobile_actions (
  parent uuid REFERENCES users(id) ON DELETE CASCADE,
  action uuid, fingerprint text NOT NULL,
  PRIMARY KEY(parent,action)
);
ALTER TABLE mobile_actions ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_actions ON mobile_actions USING
 (parent=nullif(current_setting('app.user_id',true),'')::uuid);
GRANT SELECT, INSERT ON mobile_actions TO ns_app;

CREATE TABLE mobile_devices (
  establishment_id uuid NOT NULL REFERENCES establishments(id),
  parent uuid REFERENCES users(id) ON DELETE CASCADE,
  device text, encrypted_token text NOT NULL, stamp text NOT NULL,
  expires timestamptz NOT NULL DEFAULT now()+interval '7 days',
  PRIMARY KEY(parent,device)
);
ALTER TABLE mobile_devices ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_school ON mobile_devices USING
 (establishment_id=nullif(current_setting('app.establishment_id',true),'')::uuid);
GRANT SELECT, INSERT, UPDATE, DELETE ON mobile_devices TO ns_app;
