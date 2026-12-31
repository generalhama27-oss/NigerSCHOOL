-- NIGER SCHOOL v3 : décisions de la relecture du 18/12/2026. À appliquer après 001 et 002, sur une base SANS données.
BEGIN;

-- 1. Retraits : infirmerie, devoirs en ligne
DROP TABLE medical_visits;
DROP TABLE assignments;
ALTER TABLE establishment_settings DROP COLUMN infirmary_enabled;

-- 2. Rôles de base (les permissions détaillées sont définies avec l'API)
INSERT INTO roles(code,name,scope) VALUES
 ('super_admin','Super administrateur','platform'),('direction','Direction','establishment'),
 ('cycle_manager','Responsable de cycle','establishment'),('secretariat','Secrétariat','establishment'),
 ('supervisor','Surveillant général','establishment'),('teacher','Enseignant','establishment'),
 ('accountant','Comptable','establishment'),('parent','Parent ou tuteur','establishment'),
 ('student','Élève (lecture seule)','establishment') ON CONFLICT DO NOTHING;

-- 3. Réglages par établissement, créés automatiquement
ALTER TABLE establishment_settings
  ADD COLUMN student_accounts_enabled boolean NOT NULL DEFAULT false,
  ADD COLUMN matricule_pattern varchar(60) NOT NULL DEFAULT 'NS-{YYYY}-{NNNNN}' CHECK (matricule_pattern ~ '\{N+\}');
CREATE FUNCTION create_settings() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  INSERT INTO establishment_settings(establishment_id) VALUES (NEW.id) ON CONFLICT DO NOTHING; RETURN NEW; END $$;
CREATE TRIGGER tg_settings AFTER INSERT ON establishments FOR EACH ROW EXECUTE FUNCTION create_settings();

-- 4. Comptes élèves : lecture seule, collège et lycée, activables par établissement
ALTER TABLE cycles ADD COLUMN allows_student_accounts boolean NOT NULL DEFAULT false;
ALTER TABLE students ADD COLUMN user_id uuid UNIQUE REFERENCES users(id);
CREATE TRIGGER tg_scope BEFORE INSERT OR UPDATE ON students FOR EACH ROW EXECUTE FUNCTION check_user_scope('user_id');
CREATE FUNCTION check_student_account() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF NEW.user_id IS NULL THEN RETURN NEW; END IF;
  IF NOT coalesce((SELECT student_accounts_enabled FROM establishment_settings WHERE establishment_id=NEW.establishment_id),false)
    THEN PERFORM fail('Comptes élèves non activés dans cet établissement'); END IF;
  IF NOT EXISTS (SELECT 1 FROM enrollments e JOIN school_classes c ON c.id=e.class_id JOIN levels l ON l.id=c.level_id JOIN cycles y ON y.id=l.cycle_id
     WHERE e.student_id=NEW.id AND e.status IN ('pending','active') AND y.allows_student_accounts)
    THEN PERFORM fail('Compte élève réservé aux cycles autorisés (collège et lycée)'); END IF;
  IF EXISTS (SELECT 1 FROM parents WHERE user_id=NEW.user_id) OR EXISTS (SELECT 1 FROM teachers WHERE user_id=NEW.user_id)
    THEN PERFORM fail('Cet utilisateur est déjà parent ou enseignant'); END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_student_account BEFORE INSERT OR UPDATE OF user_id ON students FOR EACH ROW EXECUTE FUNCTION check_student_account();

-- 5. Mots de passe : réinitialisation par un tiers = mot de passe provisoire et trace
ALTER TABLE users ADD COLUMN must_change_password boolean NOT NULL DEFAULT false;
CREATE FUNCTION track_password() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE actor uuid := nullif(current_setting('app.user_id',true),'')::uuid; BEGIN
  IF NEW.password_hash IS NOT DISTINCT FROM OLD.password_hash THEN RETURN NEW; END IF;
  IF actor IS NOT NULL AND actor<>NEW.id THEN
    NEW.must_change_password := true;
    IF NEW.establishment_id IS NOT NULL THEN
      INSERT INTO audit_logs(establishment_id,user_id,action,entity_type,entity_id) VALUES (NEW.establishment_id,actor,'password_reset','users',NEW.id);
    END IF;
  ELSE NEW.must_change_password := false; END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_password BEFORE UPDATE OF password_hash ON users FOR EACH ROW EXECUTE FUNCTION track_password();

-- 6. Code à usage unique (accès à distance du personnel) : le secret est chiffré par l'API
CREATE TABLE user_mfa (user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, secret_encrypted text NOT NULL,
  enabled_at timestamptz, recovery_codes_hash text[] NOT NULL DEFAULT '{}');

-- 7. Matricule configurable par établissement
CREATE TABLE matricule_counters (establishment_id uuid NOT NULL REFERENCES establishments(id), year integer NOT NULL, last_value integer NOT NULL,
  PRIMARY KEY (establishment_id, year));
CREATE FUNCTION next_matricule(p_est uuid, p_year integer DEFAULT extract(year FROM now())::integer) RETURNS text LANGUAGE plpgsql AS $$
DECLARE pat text; m text[]; yr integer; n integer; BEGIN
  SELECT matricule_pattern INTO pat FROM establishment_settings WHERE establishment_id=p_est;
  pat := coalesce(pat,'NS-{YYYY}-{NNNNN}');
  m := regexp_match(pat,'\{(N+)\}');
  yr := CASE WHEN pat LIKE '%{YYYY}%' OR pat LIKE '%{YY}%' THEN p_year ELSE 0 END;
  INSERT INTO matricule_counters VALUES (p_est,yr,1) ON CONFLICT (establishment_id,year) DO UPDATE SET last_value=matricule_counters.last_value+1 RETURNING last_value INTO n;
  RETURN replace(replace(regexp_replace(pat,'\{N+\}',lpad(n::text,length(m[1]),'0')),'{YYYY}',p_year::text),'{YY}',lpad((p_year%100)::text,2,'0'));
END $$;

-- 8. Portée des enseignants : leurs classes uniquement, sauf rôle de direction
CREATE FUNCTION is_restricted_teacher(u uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM teachers WHERE user_id=u)
     AND NOT EXISTS (SELECT 1 FROM user_roles ur JOIN roles r ON r.id=ur.role_id WHERE ur.user_id=u
                     AND r.code IN ('super_admin','direction','secretariat','cycle_manager','supervisor')) $$;
CREATE FUNCTION teacher_teaches_class(u uuid, c uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM teaching_assignments ta JOIN teachers t ON t.id=ta.teacher_id
                 JOIN school_classes s ON s.id=ta.class_id JOIN academic_years y ON y.id=s.academic_year_id
                 WHERE t.user_id=u AND ta.class_id=c AND y.is_current) $$;
CREATE FUNCTION teacher_teaches_student(u uuid, st uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM enrollments e WHERE e.student_id=st AND e.status IN ('pending','active') AND teacher_teaches_class(u,e.class_id)) $$;

-- 9. Annonces : deux types, actualités et annonces dans une rubrique
ALTER TABLE announcements
  ADD COLUMN announcement_type varchar(10) NOT NULL DEFAULT 'news' CHECK (announcement_type IN ('news','section')),
  ADD COLUMN section_class_id uuid, ADD COLUMN section_subject_id uuid,
  ADD COLUMN updated_at timestamptz,
  ADD CONSTRAINT ck_section CHECK ((announcement_type='section') = (section_class_id IS NOT NULL)),
  ADD CONSTRAINT ck_audience CHECK (audience_type IN ('establishment','cycle','class','student')),
  ADD UNIQUE (id, establishment_id),
  ADD FOREIGN KEY (section_class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
  ADD FOREIGN KEY (section_subject_id, establishment_id) REFERENCES subjects(id, establishment_id);
CREATE TABLE announcement_targets (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  announcement_id uuid NOT NULL, cycle_id uuid, class_id uuid, student_id uuid,
  CHECK (num_nonnulls(cycle_id,class_id,student_id)=1),
  FOREIGN KEY (announcement_id, establishment_id) REFERENCES announcements(id, establishment_id) ON DELETE CASCADE,
  FOREIGN KEY (cycle_id, establishment_id) REFERENCES cycles(id, establishment_id),
  FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
  FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id));
CREATE FUNCTION check_announcement() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF TG_OP='DELETE' THEN
    IF OLD.published_at IS NOT NULL THEN PERFORM fail('Annonce publiée : non supprimable'); END IF; RETURN OLD; END IF;
  IF NEW.created_by IS NOT NULL AND is_restricted_teacher(NEW.created_by) THEN
    IF NEW.audience_type IN ('establishment','cycle') THEN PERFORM fail('Un enseignant ne publie que pour ses classes ou ses élèves'); END IF;
    IF NEW.section_class_id IS NOT NULL AND NOT teacher_teaches_class(NEW.created_by, NEW.section_class_id) THEN PERFORM fail('Classe non enseignée par cet enseignant'); END IF;
  END IF;
  IF TG_OP='UPDATE' THEN
    NEW.updated_at := now();
    INSERT INTO audit_logs(establishment_id,user_id,action,entity_type,entity_id,before_data,after_data)
    VALUES (NEW.establishment_id, nullif(current_setting('app.user_id',true),'')::uuid, 'update','announcements',NEW.id,to_jsonb(OLD),to_jsonb(NEW));
  END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_announcement BEFORE INSERT OR UPDATE OR DELETE ON announcements FOR EACH ROW EXECUTE FUNCTION check_announcement();
CREATE FUNCTION check_target() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE a announcements; BEGIN
  SELECT * INTO a FROM announcements WHERE id=NEW.announcement_id;
  IF a.created_by IS NOT NULL AND is_restricted_teacher(a.created_by) THEN
    IF NEW.cycle_id IS NOT NULL OR (NEW.class_id IS NOT NULL AND NOT teacher_teaches_class(a.created_by,NEW.class_id))
       OR (NEW.student_id IS NOT NULL AND NOT teacher_teaches_student(a.created_by,NEW.student_id))
    THEN PERFORM fail('Destinataire hors des classes de cet enseignant'); END IF;
  END IF; RETURN NEW; END $$;
CREATE TRIGGER tg_target BEFORE INSERT OR UPDATE ON announcement_targets FOR EACH ROW EXECUTE FUNCTION check_target();

-- 10. Messages : conservés tels qu'envoyés ; l'enseignant écrit aux parents de ses classes ; les élèves sont en lecture seule
CREATE FUNCTION lock_message() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM fail('Message non modifiable ni supprimable'); RETURN NULL; END $$;
CREATE TRIGGER tg_msg_lock BEFORE UPDATE OR DELETE ON messages FOR EACH ROW EXECUTE FUNCTION lock_message();
CREATE FUNCTION check_recipient() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s uuid; BEGIN
  IF TG_OP='DELETE' THEN PERFORM fail('Destinataire non supprimable'); END IF;
  IF TG_OP='UPDATE' THEN
    IF NEW.message_id<>OLD.message_id OR NEW.recipient_id<>OLD.recipient_id THEN PERFORM fail('Seule la lecture peut être mise à jour'); END IF; RETURN NEW; END IF;
  SELECT sender_id INTO s FROM messages WHERE id=NEW.message_id;
  IF EXISTS (SELECT 1 FROM students WHERE user_id IN (s,NEW.recipient_id)) THEN PERFORM fail('Comptes élèves en lecture seule : pas de messagerie'); END IF;
  IF is_restricted_teacher(s) AND EXISTS (SELECT 1 FROM parents WHERE user_id=NEW.recipient_id) THEN
    IF NOT EXISTS (SELECT 1 FROM parents p JOIN student_parents sp ON sp.parent_id=p.id WHERE p.user_id=NEW.recipient_id AND teacher_teaches_student(s,sp.student_id))
    THEN PERFORM fail('Ce parent n''a pas d''enfant dans les classes de cet enseignant'); END IF;
  END IF; RETURN NEW; END $$;
CREATE TRIGGER tg_recipient BEFORE INSERT OR UPDATE OR DELETE ON message_recipients FOR EACH ROW EXECUTE FUNCTION check_recipient();

-- 11. Cours et TD : l'enseignant les rattache à sa classe, sans rendu de l'élève
CREATE TABLE course_materials (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL REFERENCES establishments(id),
  teaching_assignment_id uuid NOT NULL, kind varchar(20) NOT NULL CHECK (kind IN ('course','exercise_sheet')),
  title varchar(180) NOT NULL, description text, published_at timestamptz, created_by uuid REFERENCES users(id), created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, establishment_id),
  FOREIGN KEY (teaching_assignment_id, establishment_id) REFERENCES teaching_assignments(id, establishment_id));
CREATE TRIGGER tg_scope BEFORE INSERT OR UPDATE ON course_materials FOR EACH ROW EXECUTE FUNCTION check_user_scope('created_by');
-- Pièces jointes : types et taille contrôlés, propriétaire vérifié
ALTER TABLE documents
  ADD CONSTRAINT ck_doc_size CHECK (size_bytes <= 10485760),
  ADD CONSTRAINT ck_doc_mime CHECK (mime_type IN ('application/pdf','image/jpeg','image/png','application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','application/vnd.openxmlformats-officedocument.presentationml.presentation','text/plain'));
CREATE FUNCTION check_document_owner() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
  IF NEW.owner_type='announcement' AND NOT EXISTS (SELECT 1 FROM announcements WHERE id=NEW.owner_id AND establishment_id=NEW.establishment_id) THEN PERFORM fail('Annonce introuvable'); END IF;
  IF NEW.owner_type='course_material' AND NOT EXISTS (SELECT 1 FROM course_materials WHERE id=NEW.owner_id AND establishment_id=NEW.establishment_id) THEN PERFORM fail('Cours introuvable'); END IF;
  RETURN NEW; END $$;
CREATE TRIGGER tg_doc_owner BEFORE INSERT OR UPDATE ON documents FOR EACH ROW EXECUTE FUNCTION check_document_owner();

-- 12. Calendrier des contrôles
ALTER TABLE school_events ADD COLUMN subject_id uuid, ADD COLUMN created_by uuid REFERENCES users(id),
  DROP CONSTRAINT school_events_event_type_check,
  ADD CONSTRAINT school_events_event_type_check CHECK (event_type IN ('control','exam','holiday','meeting','other')),
  ADD CONSTRAINT ck_control CHECK (event_type NOT IN ('control','exam') OR (class_id IS NOT NULL AND subject_id IS NOT NULL)),
  ADD FOREIGN KEY (subject_id, establishment_id) REFERENCES subjects(id, establishment_id);
CREATE TRIGGER tg_scope BEFORE INSERT OR UPDATE ON school_events FOR EACH ROW EXECUTE FUNCTION check_user_scope('created_by');

-- 13. Index, isolation et droits pour les nouveautés
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT c.oid, c.conrelid::regclass t, (SELECT string_agg(quote_ident(a.attname), ',' ORDER BY k.n)
    FROM unnest(c.conkey) WITH ORDINALITY k(att,n) JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.att) cols
  FROM pg_constraint c WHERE c.contype='f' AND c.connamespace='public'::regnamespace
   AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid=c.conrelid AND i.indpred IS NULL AND i.indkey[0]=c.conkey[1])
 LOOP EXECUTE format('CREATE INDEX IF NOT EXISTS ix_fk_%s ON %s (%s)', r.oid, r.t, r.cols); END LOOP;
END $$;
DO $$ DECLARE t text; BEGIN
 FOR t IN SELECT c.table_name FROM information_schema.columns c JOIN information_schema.tables x USING (table_schema,table_name)
   WHERE c.table_schema='public' AND c.column_name='establishment_id' AND x.table_type='BASE TABLE'
     AND NOT EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname='public' AND p.tablename=c.table_name) LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
  EXECUTE format('CREATE POLICY p_tenant ON %I USING (establishment_id=tenant()) WITH CHECK (establishment_id=tenant())', t);
 END LOOP;
END $$;
ALTER TABLE user_mfa ENABLE ROW LEVEL SECURITY;
CREATE POLICY p_tenant ON user_mfa USING (user_id IN (SELECT id FROM users)) WITH CHECK (user_id IN (SELECT id FROM users));
GRANT SELECT, INSERT, UPDATE, DELETE ON announcement_targets, course_materials, matricule_counters, user_mfa TO ns_app;
REVOKE UPDATE, DELETE ON messages FROM ns_app;
COMMIT;
