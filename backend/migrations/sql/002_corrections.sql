-- NIGER SCHOOL v2 : à appliquer après 001, sur une base SANS données. PostgreSQL 15+.
BEGIN;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 1. Cohérence établissement / année / classe
ALTER TABLE teaching_assignments ADD UNIQUE (id, establishment_id);
ALTER TABLE evaluations ADD UNIQUE (id, establishment_id);
ALTER TABLE school_classes ADD UNIQUE (id, establishment_id, academic_year_id);
ALTER TABLE assignments ADD FOREIGN KEY (teaching_assignment_id, establishment_id) REFERENCES teaching_assignments(id, establishment_id);
ALTER TABLE evaluations ADD FOREIGN KEY (teaching_assignment_id, establishment_id) REFERENCES teaching_assignments(id, establishment_id);
ALTER TABLE grades ADD FOREIGN KEY (evaluation_id, establishment_id) REFERENCES evaluations(id, establishment_id);
ALTER TABLE enrollments ADD FOREIGN KEY (class_id, establishment_id, academic_year_id) REFERENCES school_classes(id, establishment_id, academic_year_id);
ALTER TABLE teaching_assignments ADD FOREIGN KEY (class_id, establishment_id, academic_year_id) REFERENCES school_classes(id, establishment_id, academic_year_id),
  ADD FOREIGN KEY (class_id, subject_id) REFERENCES class_subjects(class_id, subject_id);
ALTER TABLE timetable_slots ADD FOREIGN KEY (class_id, establishment_id, academic_year_id) REFERENCES school_classes(id, establishment_id, academic_year_id);

CREATE FUNCTION fail(msg text) RETURNS void LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION '%', msg USING ERRCODE='check_violation'; END $$;

CREATE FUNCTION check_user_scope() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE col text; uid uuid;
BEGIN
  FOREACH col IN ARRAY TG_ARGV LOOP
    uid := (to_jsonb(NEW)->>col)::uuid;
    IF EXISTS (SELECT 1 FROM users WHERE id=uid AND establishment_id IS NOT NULL AND establishment_id IS DISTINCT FROM NEW.establishment_id)
    THEN PERFORM fail('Utilisateur d''un autre établissement : '||col); END IF;
  END LOOP; RETURN NEW;
END $$;
ALTER TABLE message_recipients ADD COLUMN establishment_id uuid NOT NULL REFERENCES establishments(id);
ALTER TABLE messages ADD UNIQUE (id, establishment_id);
ALTER TABLE message_recipients ADD FOREIGN KEY (message_id, establishment_id) REFERENCES messages(id, establishment_id);
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT * FROM (VALUES ('user_roles','user_id'),('parents','user_id'),('teachers','user_id'),('staff','user_id'),
  ('grades','entered_by'',''validated_by'),('attendance_records','recorded_by'),('disciplinary_records','created_by'),
  ('medical_visits','recorded_by'),('invoices','created_by'),('payments','received_by'),('announcements','created_by'),
  ('messages','sender_id'),('message_recipients','recipient_id'),('notifications','user_id'),('documents','uploaded_by')) v(t,c)
 LOOP EXECUTE format('CREATE TRIGGER tg_scope BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION check_user_scope(''%s'')', r.t, r.c); END LOOP;
END $$;

-- 2. Cycles : notation numérique ou compétences, périodes, séries
ALTER TABLE cycles ADD COLUMN assessment_mode varchar(12) NOT NULL DEFAULT 'numeric' CHECK (assessment_mode IN ('numeric','competency'));
ALTER TABLE academic_periods ADD COLUMN cycle_id uuid, ADD COLUMN is_locked boolean NOT NULL DEFAULT false,
  ADD FOREIGN KEY (cycle_id, establishment_id) REFERENCES cycles(id, establishment_id),
  DROP CONSTRAINT academic_periods_academic_year_id_sequence_no_key,
  ADD CONSTRAINT uq_period UNIQUE NULLS NOT DISTINCT (academic_year_id, cycle_id, sequence_no);
CREATE TABLE streams (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  code varchar(20) NOT NULL, name varchar(80) NOT NULL, UNIQUE (establishment_id, code), UNIQUE (id, establishment_id));
ALTER TABLE school_classes ADD COLUMN stream_id uuid, ADD FOREIGN KEY (stream_id, establishment_id) REFERENCES streams(id, establishment_id);

CREATE VIEW class_cycle WITH (security_invoker=true) AS
  SELECT s.id class_id, s.academic_year_id, c.id cycle_id, c.assessment_mode
  FROM school_classes s JOIN levels l ON l.id=s.level_id JOIN cycles c ON c.id=l.cycle_id;

CREATE FUNCTION check_scheme() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF (SELECT assessment_mode FROM cycles WHERE id=NEW.cycle_id)='competency' THEN PERFORM fail('Pas de barème numérique pour un cycle par compétences'); END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_scheme BEFORE INSERT OR UPDATE ON grading_schemes FOR EACH ROW EXECUTE FUNCTION check_scheme();

CREATE FUNCTION check_evaluation() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c class_cycle; p academic_periods;
BEGIN
  SELECT cc.* INTO c FROM teaching_assignments t JOIN class_cycle cc ON cc.class_id=t.class_id WHERE t.id=NEW.teaching_assignment_id;
  SELECT * INTO p FROM academic_periods WHERE id=NEW.academic_period_id;
  IF c.assessment_mode='competency' THEN PERFORM fail('Évaluation numérique interdite pour ce cycle'); END IF;
  IF p.academic_year_id<>c.academic_year_id OR (p.cycle_id IS NOT NULL AND p.cycle_id<>c.cycle_id) THEN PERFORM fail('Période incompatible avec la classe'); END IF;
  IF (SELECT cycle_id FROM grading_schemes WHERE id=NEW.grading_scheme_id)<>c.cycle_id THEN PERFORM fail('Barème d''un autre cycle'); END IF;
  IF EXISTS (SELECT 1 FROM grades WHERE evaluation_id=NEW.id AND score>NEW.max_score) THEN PERFORM fail('Des notes dépassent ce barème'); END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_evaluation BEFORE INSERT OR UPDATE ON evaluations FOR EACH ROW EXECUTE FUNCTION check_evaluation();

-- 3. Notes et compétences : bornes, inscription, circuit de publication (D4 proposé), audit
CREATE TABLE competency_domains (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  cycle_id uuid NOT NULL, name varchar(120) NOT NULL, UNIQUE (id, establishment_id), UNIQUE (cycle_id, name),
  FOREIGN KEY (cycle_id, establishment_id) REFERENCES cycles(id, establishment_id));
CREATE TABLE competencies (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  domain_id uuid NOT NULL, label varchar(200) NOT NULL, UNIQUE (id, establishment_id), UNIQUE (domain_id, label),
  FOREIGN KEY (domain_id, establishment_id) REFERENCES competency_domains(id, establishment_id));
CREATE TABLE competency_assessments (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  student_id uuid NOT NULL, competency_id uuid NOT NULL, academic_period_id uuid NOT NULL, class_id uuid NOT NULL,
  level varchar(12) NOT NULL CHECK (level IN ('acquired','in_progress','not_acquired')), observation text,
  status grade_status NOT NULL DEFAULT 'draft', entered_by uuid REFERENCES users(id),
  UNIQUE (student_id, competency_id, academic_period_id),
  FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
  FOREIGN KEY (competency_id, establishment_id) REFERENCES competencies(id, establishment_id),
  FOREIGN KEY (academic_period_id, establishment_id) REFERENCES academic_periods(id, establishment_id),
  FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id));
CREATE TRIGGER tg_scope BEFORE INSERT OR UPDATE ON competency_assessments FOR EACH ROW EXECUTE FUNCTION check_user_scope('entered_by');

CREATE FUNCTION enrolled(s uuid, c uuid) RETURNS boolean LANGUAGE sql STABLE AS
$$ SELECT EXISTS (SELECT 1 FROM enrollments WHERE student_id=s AND class_id=c AND status IN ('pending','active','completed')) $$;

CREATE FUNCTION guard_result() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r jsonb; cls uuid; per uuid; c class_cycle; p academic_periods; why text := nullif(current_setting('app.correction_reason', true),'');
BEGIN
  IF TG_OP='DELETE' THEN
    IF OLD.status<>'draft' THEN PERFORM fail('Suppression interdite hors brouillon'); END IF; RETURN OLD; END IF;
  r := to_jsonb(NEW);
  IF TG_TABLE_NAME='grades' THEN
    SELECT t.class_id, e.academic_period_id INTO cls, per FROM evaluations e JOIN teaching_assignments t ON t.id=e.teaching_assignment_id WHERE e.id=(r->>'evaluation_id')::uuid;
    IF (r->>'score')::numeric > (SELECT max_score FROM evaluations WHERE id=(r->>'evaluation_id')::uuid) THEN PERFORM fail('Note supérieure au barème'); END IF;
  ELSE
    cls := (r->>'class_id')::uuid; per := (r->>'academic_period_id')::uuid;
    SELECT * INTO c FROM class_cycle WHERE class_id=cls;
    SELECT * INTO p FROM academic_periods WHERE id=per;
    IF c.assessment_mode<>'competency' OR p.academic_year_id<>c.academic_year_id OR (p.cycle_id IS NOT NULL AND p.cycle_id<>c.cycle_id)
       OR (SELECT d.cycle_id FROM competencies k JOIN competency_domains d ON d.id=k.domain_id WHERE k.id=(r->>'competency_id')::uuid)<>c.cycle_id
    THEN PERFORM fail('Compétence, classe et période incohérentes'); END IF;
  END IF;
  IF NOT enrolled(NEW.student_id, cls) THEN PERFORM fail('Élève non inscrit dans la classe'); END IF;
  IF (SELECT is_locked FROM academic_periods WHERE id=per) AND why IS NULL AND (TG_OP='INSERT' OR NEW.status=OLD.status)
  THEN PERFORM fail('Période verrouillée'); END IF;
  IF TG_OP='INSERT' THEN
    IF NEW.status<>'draft' THEN PERFORM fail('Un résultat se crée en brouillon'); END IF;
  ELSIF NEW.status<>OLD.status THEN
    IF (OLD.status::text||'>'||NEW.status::text) NOT IN ('draft>submitted','submitted>draft','submitted>validated','validated>draft','validated>published','published>void')
    THEN PERFORM fail('Transition de statut interdite'); END IF;
    IF NEW.status='void' AND why IS NULL THEN PERFORM fail('Motif obligatoire'); END IF;
  ELSIF OLD.status<>'draft' AND to_jsonb(NEW)<>to_jsonb(OLD) THEN
    IF OLD.status<>'published' OR why IS NULL THEN PERFORM fail('Résultat non modifiable sans retour en brouillon ou motif'); END IF;
  END IF;
  IF TG_OP='UPDATE' THEN
    INSERT INTO audit_logs(establishment_id,user_id,action,entity_type,entity_id,before_data,after_data)
    VALUES (NEW.establishment_id, nullif(current_setting('app.user_id',true),'')::uuid, coalesce('correction: '||why,'update'), TG_TABLE_NAME, NEW.id, to_jsonb(OLD), to_jsonb(NEW));
  END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_grade BEFORE INSERT OR UPDATE OR DELETE ON grades FOR EACH ROW EXECUTE FUNCTION guard_result();
CREATE TRIGGER tg_comp BEFORE INSERT OR UPDATE OR DELETE ON competency_assessments FOR EACH ROW EXECUTE FUNCTION guard_result();

-- 4. Bulletins versionnés (périodiques ou annuels) et figés après publication
ALTER TABLE report_cards ADD COLUMN academic_year_id uuid NOT NULL, ADD COLUMN version integer NOT NULL DEFAULT 1 CHECK (version>0),
  ALTER COLUMN academic_period_id DROP NOT NULL, ALTER COLUMN grading_scheme_id DROP NOT NULL,
  ADD FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id),
  DROP CONSTRAINT report_cards_student_id_academic_period_id_key,
  ADD CONSTRAINT uq_report UNIQUE NULLS NOT DISTINCT (student_id, academic_year_id, academic_period_id, version),
  ADD UNIQUE (id, establishment_id);
CREATE TABLE report_card_lines (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  report_card_id uuid NOT NULL, label varchar(200) NOT NULL, coefficient numeric(6,2), average numeric(7,3), level varchar(12), appreciation text,
  FOREIGN KEY (report_card_id, establishment_id) REFERENCES report_cards(id, establishment_id));
CREATE FUNCTION guard_report() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF TG_TABLE_NAME='report_cards' THEN
    IF OLD.status IN ('published','archived') AND (TG_OP='DELETE' OR NOT (NEW.status='archived' AND to_jsonb(NEW)-'status'=to_jsonb(OLD)-'status'))
    THEN PERFORM fail('Bulletin publié : créer une nouvelle version'); END IF;
  ELSIF EXISTS (SELECT 1 FROM report_cards WHERE status IN ('published','archived') AND id=((CASE WHEN TG_OP='DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END)->>'report_card_id')::uuid)
    THEN PERFORM fail('Bulletin publié : lignes figées'); END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW; END $$;
CREATE TRIGGER tg_report BEFORE UPDATE OR DELETE ON report_cards FOR EACH ROW EXECUTE FUNCTION guard_report();
CREATE TRIGGER tg_report_line BEFORE INSERT OR UPDATE OR DELETE ON report_card_lines FOR EACH ROW EXECUTE FUNCTION guard_report();

-- 5. Inscriptions, présences, emplois du temps
CREATE FUNCTION check_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE cap integer; BEGIN
  IF NEW.status NOT IN ('pending','active') THEN RETURN NEW; END IF;
  SELECT capacity INTO cap FROM school_classes WHERE id=NEW.class_id FOR UPDATE;
  IF cap IS NOT NULL AND (SELECT count(*) FROM enrollments WHERE class_id=NEW.class_id AND id<>NEW.id AND status IN ('pending','active'))>=cap
  THEN PERFORM fail('Classe complète'); END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_capacity BEFORE INSERT OR UPDATE ON enrollments FOR EACH ROW EXECUTE FUNCTION check_capacity();
ALTER TABLE attendance_records ALTER COLUMN period_label SET DEFAULT 'journee', ALTER COLUMN period_label SET NOT NULL,
  ADD COLUMN justification_status varchar(10) CHECK (justification_status IN ('pending','accepted','rejected'));
CREATE FUNCTION check_attendance() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF NOT enrolled(NEW.student_id, NEW.class_id) THEN PERFORM fail('Élève non inscrit dans la classe'); END IF; RETURN NEW; END $$;
CREATE TRIGGER tg_attendance BEFORE INSERT OR UPDATE ON attendance_records FOR EACH ROW EXECUTE FUNCTION check_attendance();
CREATE TYPE timerange AS RANGE (subtype = time);
ALTER TABLE timetable_slots
  ADD CONSTRAINT no_teacher_overlap EXCLUDE USING gist (academic_year_id WITH =, teacher_id WITH =, day_of_week WITH =, timerange(start_time,end_time) WITH &&),
  ADD CONSTRAINT no_class_overlap EXCLUDE USING gist (academic_year_id WITH =, class_id WITH =, day_of_week WITH =, timerange(start_time,end_time) WITH &&),
  ADD CONSTRAINT no_room_overlap EXCLUDE USING gist (academic_year_id WITH =, room_id WITH =, day_of_week WITH =, timerange(start_time,end_time) WITH &&);

-- 6. Finance : pas de trop-perçu, pas de suppression, contre-passation motivée
ALTER TABLE invoice_lines ADD CHECK (line_total = round(quantity*unit_amount, 2));
CREATE FUNCTION guard_payment() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE inv invoices; BEGIN
  IF TG_OP='DELETE' THEN PERFORM fail('Suppression interdite : contre-passer le paiement'); END IF;
  SELECT * INTO inv FROM invoices WHERE id=NEW.invoice_id FOR UPDATE;
  IF inv.status IN ('draft','cancelled') THEN PERFORM fail('Facture non encaissable'); END IF;
  IF TG_OP='UPDATE' THEN
    IF OLD.status='reversed' OR to_jsonb(NEW)-'status'-'reversal_reason' <> to_jsonb(OLD)-'status'-'reversal_reason' THEN PERFORM fail('Paiement immuable'); END IF;
  END IF;
  IF NEW.status='reversed' AND coalesce(trim(NEW.reversal_reason),'')='' THEN PERFORM fail('Motif d''annulation obligatoire'); END IF;
  IF NEW.status='confirmed' AND NEW.amount + (SELECT coalesce(sum(amount),0) FROM payments WHERE invoice_id=NEW.invoice_id AND id<>NEW.id AND status='confirmed') > inv.total_amount
  THEN PERFORM fail('Le paiement dépasse le solde'); END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_payment BEFORE INSERT OR UPDATE OR DELETE ON payments FOR EACH ROW EXECUTE FUNCTION guard_payment();
CREATE FUNCTION refresh_invoice() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE paid numeric; BEGIN
  SELECT coalesce(sum(amount),0) INTO paid FROM payments WHERE invoice_id=NEW.invoice_id AND status='confirmed';
  UPDATE invoices SET status=(CASE WHEN paid>=total_amount THEN 'paid' WHEN paid>0 THEN 'partially_paid'
    WHEN due_date<current_date THEN 'overdue' ELSE 'issued' END)::invoice_status WHERE id=NEW.invoice_id;
  RETURN NULL; END $$;
CREATE TRIGGER tg_payment_after AFTER INSERT OR UPDATE ON payments FOR EACH ROW EXECUTE FUNCTION refresh_invoice();
CREATE FUNCTION guard_invoice() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF OLD.status<>'draft' THEN
    IF TG_OP='DELETE' THEN PERFORM fail('Facture émise : annuler, ne pas supprimer'); END IF;
    IF NEW.status='draft' OR to_jsonb(NEW)-'status'-'due_date' <> to_jsonb(OLD)-'status'-'due_date' THEN PERFORM fail('Facture émise immuable'); END IF;
    IF NEW.status='cancelled' AND EXISTS (SELECT 1 FROM payments WHERE invoice_id=OLD.id AND status='confirmed') THEN PERFORM fail('Contre-passer les paiements avant annulation'); END IF;
  END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW; END $$;
CREATE TRIGGER tg_invoice BEFORE UPDATE OR DELETE ON invoices FOR EACH ROW EXECUTE FUNCTION guard_invoice();
CREATE FUNCTION guard_line() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r jsonb; BEGIN
  r := CASE WHEN TG_OP='INSERT' THEN to_jsonb(NEW) ELSE to_jsonb(OLD) END;
  IF (SELECT status FROM invoices WHERE id=(r->>'invoice_id')::uuid)<>'draft' OR (TG_OP='UPDATE' AND (SELECT status FROM invoices WHERE id=NEW.invoice_id)<>'draft')
  THEN PERFORM fail('Lignes figées après émission'); END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW; END $$;
CREATE TRIGGER tg_line BEFORE INSERT OR UPDATE OR DELETE ON invoice_lines FOR EACH ROW EXECUTE FUNCTION guard_line();

-- 7. Fonctions prévues au cahier sans table
CREATE TABLE establishment_settings (establishment_id uuid PRIMARY KEY REFERENCES establishments(id),
  infirmary_enabled boolean NOT NULL DEFAULT false, settings jsonb NOT NULL DEFAULT '{}');
CREATE TABLE school_events (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  class_id uuid, event_type varchar(20) NOT NULL CHECK (event_type IN ('exam','holiday','meeting','other')), title varchar(180) NOT NULL,
  starts_at timestamptz NOT NULL, ends_at timestamptz, CHECK (ends_at IS NULL OR ends_at>=starts_at),
  FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id));
CREATE TABLE service_requests (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  student_id uuid NOT NULL, requested_by uuid NOT NULL REFERENCES users(id), request_type varchar(30) NOT NULL, details text,
  status varchar(20) NOT NULL DEFAULT 'submitted' CHECK (status IN ('submitted','processing','completed','rejected')),
  created_at timestamptz NOT NULL DEFAULT now(), FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id));
CREATE TRIGGER tg_scope BEFORE INSERT OR UPDATE ON service_requests FOR EACH ROW EXECUTE FUNCTION check_user_scope('requested_by');
CREATE TABLE password_reset_tokens (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE, expires_at timestamptz NOT NULL, used_at timestamptz);
CREATE TABLE login_events (id bigserial PRIMARY KEY, user_id uuid REFERENCES users(id), succeeded boolean NOT NULL, ip_address inet, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE device_tokens (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE, token text NOT NULL UNIQUE);

-- 8. Journal en ajout seul
CREATE FUNCTION append_only() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM fail('Journal non modifiable'); RETURN NULL; END $$;
CREATE TRIGGER tg_audit BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_logs FOR EACH STATEMENT EXECUTE FUNCTION append_only();
CREATE TRIGGER tg_pay_trunc BEFORE TRUNCATE ON payments FOR EACH STATEMENT EXECUTE FUNCTION append_only();

-- 9. Index manquants sur les clés étrangères
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT c.oid, c.conrelid::regclass t, (SELECT string_agg(quote_ident(a.attname), ',' ORDER BY k.n)
    FROM unnest(c.conkey) WITH ORDINALITY k(att,n) JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.att) cols
  FROM pg_constraint c WHERE c.contype='f' AND c.connamespace='public'::regnamespace
   AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid=c.conrelid AND i.indpred IS NULL AND i.indkey[0]=c.conkey[1])
 LOOP EXECUTE format('CREATE INDEX IF NOT EXISTS ix_fk_%s ON %s (%s)', r.oid, r.t, r.cols); END LOOP;
END $$;

-- 10. Isolation par établissement (RLS). L'API se connecte avec un compte membre de ns_app, jamais propriétaire.
DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ns_app') THEN CREATE ROLE ns_app NOLOGIN; END IF; END $$;
GRANT USAGE ON SCHEMA public TO ns_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ns_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO ns_app;
REVOKE DELETE ON payments, audit_logs FROM ns_app; REVOKE UPDATE ON audit_logs FROM ns_app;
REVOKE INSERT, UPDATE, DELETE ON roles, permissions, role_permissions, establishments FROM ns_app;
CREATE FUNCTION tenant() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.establishment_id', true),'')::uuid $$;
DO $$ DECLARE t text; BEGIN
 FOR t IN SELECT table_name FROM information_schema.columns c JOIN information_schema.tables USING (table_schema,table_name)
   WHERE table_schema='public' AND column_name='establishment_id' AND table_type='BASE TABLE' LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
  EXECUTE format('CREATE POLICY p_tenant ON %I USING (establishment_id=tenant()) WITH CHECK (establishment_id=tenant())', t);
 END LOOP;
 FOREACH t IN ARRAY ARRAY['refresh_tokens','password_reset_tokens','login_events','device_tokens'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
  EXECUTE format('CREATE POLICY p_tenant ON %I USING (user_id IN (SELECT id FROM users)) WITH CHECK (user_id IN (SELECT id FROM users))', t);
 END LOOP;
END $$;
ALTER TABLE establishments ENABLE ROW LEVEL SECURITY;
CREATE POLICY p_tenant ON establishments USING (id=tenant());
-- Seule porte d'entrée avant de connaître l'établissement : la connexion
CREATE FUNCTION auth_lookup(p_username text) RETURNS TABLE(id uuid, establishment_id uuid, password_hash text, is_active boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public AS $$ SELECT id, establishment_id, password_hash, is_active FROM users WHERE username=p_username $$;
REVOKE ALL ON FUNCTION auth_lookup(text) FROM PUBLIC; GRANT EXECUTE ON FUNCTION auth_lookup(text) TO ns_app;
COMMIT;
