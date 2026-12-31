-- NIGER SCHOOL - PostgreSQL initial schema
-- PostgreSQL 16+ | UTF-8 | timezone policy: store timestamptz, display Africa/Niamey
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TYPE record_status AS ENUM ('active','inactive','archived');
CREATE TYPE enrollment_status AS ENUM ('pending','active','transferred','withdrawn','completed','cancelled');
CREATE TYPE attendance_status AS ENUM ('present','absent','late','excused');
CREATE TYPE grade_status AS ENUM ('draft','submitted','validated','published','void');
CREATE TYPE invoice_status AS ENUM ('draft','issued','partially_paid','paid','overdue','cancelled');
CREATE TYPE payment_status AS ENUM ('pending','confirmed','reversed');
CREATE TYPE payment_method AS ENUM ('cash','cheque','bank_transfer','mobile_money','other');
CREATE TYPE publication_status AS ENUM ('draft','validated','published','archived');

CREATE TABLE establishments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code varchar(30) NOT NULL UNIQUE,
    name varchar(180) NOT NULL,
    address text,
    city varchar(100) NOT NULL DEFAULT 'Niamey',
    country varchar(100) NOT NULL DEFAULT 'Niger',
    phone varchar(40),
    email varchar(180),
    logo_path text,
    timezone varchar(60) NOT NULL DEFAULT 'Africa/Niamey',
    currency char(3) NOT NULL DEFAULT 'XOF',
    status record_status NOT NULL DEFAULT 'active',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE academic_years (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    label varchar(30) NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    is_current boolean NOT NULL DEFAULT false,
    status record_status NOT NULL DEFAULT 'active',
    CHECK (start_date < end_date),
    UNIQUE (establishment_id, label),
    UNIQUE (id, establishment_id)
);
CREATE UNIQUE INDEX uq_current_academic_year
ON academic_years(establishment_id) WHERE is_current = true;

CREATE TABLE academic_periods (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    academic_year_id uuid NOT NULL,
    name varchar(80) NOT NULL,
    period_type varchar(30) NOT NULL DEFAULT 'term',
    sequence_no smallint NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    UNIQUE (academic_year_id, sequence_no),
    UNIQUE (id, establishment_id),
    FOREIGN KEY (academic_year_id, establishment_id)
      REFERENCES academic_years(id, establishment_id),
    CHECK (start_date <= end_date)
);

CREATE TABLE cycles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    code varchar(20) NOT NULL,
    name varchar(80) NOT NULL,
    display_order smallint NOT NULL,
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (establishment_id, code),
    UNIQUE (id, establishment_id)
);

CREATE TABLE levels (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    cycle_id uuid NOT NULL,
    code varchar(30) NOT NULL,
    name varchar(100) NOT NULL,
    display_order smallint NOT NULL,
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (cycle_id, code),
    UNIQUE (id, establishment_id),
    FOREIGN KEY (cycle_id, establishment_id) REFERENCES cycles(id, establishment_id)
);

CREATE TABLE school_classes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    level_id uuid NOT NULL,
    academic_year_id uuid NOT NULL,
    name varchar(80) NOT NULL,
    capacity integer CHECK (capacity IS NULL OR capacity > 0),
    room_label varchar(80),
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (id, establishment_id),
    UNIQUE (level_id, academic_year_id, name),
    FOREIGN KEY (level_id, establishment_id) REFERENCES levels(id, establishment_id),
    FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id)
);

-- Identity, authentication and RBAC
CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid REFERENCES establishments(id),
    username varchar(80) NOT NULL UNIQUE,
    email varchar(180),
    phone varchar(40),
    password_hash text NOT NULL,
    preferred_language varchar(5) NOT NULL DEFAULT 'fr'
      CHECK (preferred_language IN ('fr','en','ha')),
    is_active boolean NOT NULL DEFAULT true,
    last_login_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_users_email ON users(lower(email)) WHERE email IS NOT NULL;

CREATE TABLE roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code varchar(60) NOT NULL UNIQUE,
    name varchar(100) NOT NULL,
    description text,
    scope varchar(20) NOT NULL DEFAULT 'establishment'
      CHECK (scope IN ('platform','establishment'))
);
CREATE TABLE permissions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code varchar(100) NOT NULL UNIQUE,
    description text NOT NULL
);
CREATE TABLE user_roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id uuid NOT NULL REFERENCES roles(id),
    establishment_id uuid REFERENCES establishments(id),
    assigned_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_user_role_scope
ON user_roles(user_id, role_id, COALESCE(establishment_id, '00000000-0000-0000-0000-000000000000'::uuid));
CREATE TABLE role_permissions (
    role_id uuid NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id uuid NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);
CREATE TABLE refresh_tokens (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- People
CREATE TABLE students (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    matricule varchar(40) NOT NULL,
    first_name varchar(100) NOT NULL,
    last_name varchar(100) NOT NULL,
    gender varchar(20),
    birth_date date,
    birth_place varchar(120),
    address text,
    photo_path text,
    status record_status NOT NULL DEFAULT 'active',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (establishment_id, matricule),
    UNIQUE (id, establishment_id)
);
CREATE INDEX ix_students_name ON students(establishment_id, last_name, first_name);

CREATE TABLE parents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    user_id uuid UNIQUE REFERENCES users(id),
    first_name varchar(100) NOT NULL,
    last_name varchar(100) NOT NULL,
    phone varchar(40) NOT NULL,
    email varchar(180),
    address text,
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (id, establishment_id)
);
CREATE TABLE student_parents (
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    parent_id uuid NOT NULL,
    relationship varchar(40) NOT NULL,
    is_legal_guardian boolean NOT NULL DEFAULT false,
    is_primary_contact boolean NOT NULL DEFAULT false,
    receives_notifications boolean NOT NULL DEFAULT true,
    PRIMARY KEY (student_id, parent_id),
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
    FOREIGN KEY (parent_id, establishment_id) REFERENCES parents(id, establishment_id)
);
CREATE TABLE teachers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    user_id uuid UNIQUE REFERENCES users(id),
    employee_number varchar(40) NOT NULL,
    specialty varchar(120),
    hire_date date,
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (establishment_id, employee_number),
    UNIQUE (id, establishment_id)
);
CREATE TABLE staff (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    user_id uuid UNIQUE REFERENCES users(id),
    employee_number varchar(40) NOT NULL,
    job_title varchar(120) NOT NULL,
    hire_date date,
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (establishment_id, employee_number)
);

-- Enrolments and subjects
CREATE TABLE enrollments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    academic_year_id uuid NOT NULL,
    class_id uuid NOT NULL,
    enrollment_date date NOT NULL DEFAULT CURRENT_DATE,
    status enrollment_status NOT NULL DEFAULT 'pending',
    notes text,
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
    FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id),
    FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
    UNIQUE (id, establishment_id)
);
CREATE UNIQUE INDEX uq_student_one_active_enrollment
ON enrollments(student_id, academic_year_id)
WHERE status IN ('pending','active');

CREATE TABLE subjects (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    code varchar(30) NOT NULL,
    name varchar(100) NOT NULL,
    description text,
    status record_status NOT NULL DEFAULT 'active',
    UNIQUE (establishment_id, code),
    UNIQUE (id, establishment_id)
);
CREATE TABLE class_subjects (
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    class_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    weekly_hours numeric(4,1),
    coefficient numeric(5,2) NOT NULL DEFAULT 1 CHECK (coefficient > 0),
    PRIMARY KEY (class_id, subject_id),
    FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
    FOREIGN KEY (subject_id, establishment_id) REFERENCES subjects(id, establishment_id)
);
CREATE TABLE teaching_assignments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    teacher_id uuid NOT NULL,
    class_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    academic_year_id uuid NOT NULL,
    status record_status NOT NULL DEFAULT 'active',
    FOREIGN KEY (teacher_id, establishment_id) REFERENCES teachers(id, establishment_id),
    FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
    FOREIGN KEY (subject_id, establishment_id) REFERENCES subjects(id, establishment_id),
    FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id),
    UNIQUE (teacher_id, class_id, subject_id, academic_year_id)
);
CREATE TABLE rooms (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    name varchar(80) NOT NULL,
    capacity integer CHECK (capacity IS NULL OR capacity > 0),
    UNIQUE (establishment_id, name),
    UNIQUE (id, establishment_id)
);
CREATE TABLE timetable_slots (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    class_id uuid NOT NULL,
    teacher_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    room_id uuid,
    academic_year_id uuid NOT NULL,
    day_of_week smallint NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    start_time time NOT NULL,
    end_time time NOT NULL,
    FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
    FOREIGN KEY (teacher_id, establishment_id) REFERENCES teachers(id, establishment_id),
    FOREIGN KEY (subject_id, establishment_id) REFERENCES subjects(id, establishment_id),
    FOREIGN KEY (room_id, establishment_id) REFERENCES rooms(id, establishment_id),
    FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id),
    CHECK (start_time < end_time)
);

-- Assessment configuration is independent for each cycle
CREATE TABLE grading_schemes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    cycle_id uuid NOT NULL,
    name varchar(120) NOT NULL,
    scale_max numeric(6,2) NOT NULL DEFAULT 20 CHECK (scale_max > 0),
    rounding_decimals smallint NOT NULL DEFAULT 2 CHECK (rounding_decimals BETWEEN 0 AND 4),
    calculation_method varchar(30) NOT NULL DEFAULT 'weighted_average'
      CHECK (calculation_method IN ('weighted_average','simple_average','custom')),
    is_default boolean NOT NULL DEFAULT false,
    valid_from date,
    valid_to date,
    status record_status NOT NULL DEFAULT 'active',
    FOREIGN KEY (cycle_id, establishment_id) REFERENCES cycles(id, establishment_id),
    UNIQUE (id, establishment_id)
);
CREATE UNIQUE INDEX uq_default_grading_scheme_per_cycle
ON grading_schemes(establishment_id, cycle_id) WHERE is_default = true AND status = 'active';

CREATE TABLE grading_rules (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    grading_scheme_id uuid NOT NULL,
    level_id uuid,
    subject_id uuid,
    coefficient numeric(6,2) NOT NULL DEFAULT 1 CHECK (coefficient > 0),
    minimum_pass_score numeric(6,2),
    FOREIGN KEY (grading_scheme_id, establishment_id) REFERENCES grading_schemes(id, establishment_id),
    FOREIGN KEY (level_id, establishment_id) REFERENCES levels(id, establishment_id),
    FOREIGN KEY (subject_id, establishment_id) REFERENCES subjects(id, establishment_id),
    CHECK (minimum_pass_score IS NULL OR minimum_pass_score >= 0)
);

CREATE TABLE assignments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    teaching_assignment_id uuid NOT NULL REFERENCES teaching_assignments(id),
    title varchar(180) NOT NULL,
    instructions text,
    published_at timestamptz,
    due_at timestamptz,
    attachment_path text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE evaluations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    teaching_assignment_id uuid NOT NULL REFERENCES teaching_assignments(id),
    academic_period_id uuid NOT NULL,
    grading_scheme_id uuid NOT NULL,
    title varchar(180) NOT NULL,
    evaluation_date date NOT NULL,
    max_score numeric(6,2) NOT NULL CHECK (max_score > 0),
    coefficient numeric(6,2) NOT NULL DEFAULT 1 CHECK (coefficient > 0),
    status publication_status NOT NULL DEFAULT 'draft',
    FOREIGN KEY (academic_period_id, establishment_id) REFERENCES academic_periods(id, establishment_id),
    FOREIGN KEY (grading_scheme_id, establishment_id) REFERENCES grading_schemes(id, establishment_id)
);
CREATE TABLE grades (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    evaluation_id uuid NOT NULL REFERENCES evaluations(id),
    student_id uuid NOT NULL,
    score numeric(7,2) NOT NULL CHECK (score >= 0),
    status grade_status NOT NULL DEFAULT 'draft',
    comment text,
    entered_by uuid REFERENCES users(id),
    validated_by uuid REFERENCES users(id),
    validated_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
    UNIQUE (evaluation_id, student_id)
);
CREATE TABLE report_cards (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    academic_period_id uuid NOT NULL,
    grading_scheme_id uuid NOT NULL,
    general_average numeric(7,3),
    class_rank integer,
    decision varchar(80),
    pdf_path text,
    status publication_status NOT NULL DEFAULT 'draft',
    generated_at timestamptz,
    published_at timestamptz,
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
    FOREIGN KEY (academic_period_id, establishment_id) REFERENCES academic_periods(id, establishment_id),
    FOREIGN KEY (grading_scheme_id, establishment_id) REFERENCES grading_schemes(id, establishment_id),
    UNIQUE (student_id, academic_period_id)
);

-- Attendance and student life
CREATE TABLE attendance_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    class_id uuid NOT NULL,
    recorded_by uuid REFERENCES users(id),
    attendance_date date NOT NULL,
    period_label varchar(40),
    status attendance_status NOT NULL,
    justification text,
    justified_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
    FOREIGN KEY (class_id, establishment_id) REFERENCES school_classes(id, establishment_id),
    UNIQUE (student_id, attendance_date, period_label)
);
CREATE TABLE disciplinary_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    incident_at timestamptz NOT NULL,
    category varchar(80) NOT NULL,
    description text NOT NULL,
    action_taken text,
    access_level varchar(30) NOT NULL DEFAULT 'restricted',
    created_by uuid REFERENCES users(id),
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id)
);
CREATE TABLE medical_visits (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    visit_at timestamptz NOT NULL DEFAULT now(),
    reason text,
    action_taken text,
    restricted_notes text,
    recorded_by uuid REFERENCES users(id),
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id)
);

-- Tuition fees only
CREATE TABLE fee_types (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    code varchar(30) NOT NULL,
    name varchar(100) NOT NULL,
    UNIQUE (establishment_id, code),
    UNIQUE (id, establishment_id)
);
CREATE TABLE fee_structures (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    academic_year_id uuid NOT NULL,
    level_id uuid NOT NULL,
    fee_type_id uuid NOT NULL,
    amount numeric(12,2) NOT NULL CHECK (amount >= 0),
    due_date date,
    FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id),
    FOREIGN KEY (level_id, establishment_id) REFERENCES levels(id, establishment_id),
    FOREIGN KEY (fee_type_id, establishment_id) REFERENCES fee_types(id, establishment_id),
    UNIQUE (academic_year_id, level_id, fee_type_id)
);
CREATE TABLE invoices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    student_id uuid NOT NULL,
    academic_year_id uuid NOT NULL,
    invoice_number varchar(50) NOT NULL,
    issued_at date NOT NULL DEFAULT CURRENT_DATE,
    due_date date,
    currency char(3) NOT NULL DEFAULT 'XOF',
    total_amount numeric(12,2) NOT NULL CHECK (total_amount >= 0),
    status invoice_status NOT NULL DEFAULT 'draft',
    created_by uuid REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (student_id, establishment_id) REFERENCES students(id, establishment_id),
    FOREIGN KEY (academic_year_id, establishment_id) REFERENCES academic_years(id, establishment_id),
    UNIQUE (establishment_id, invoice_number),
    UNIQUE (id, establishment_id)
);
CREATE TABLE invoice_lines (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    invoice_id uuid NOT NULL,
    fee_type_id uuid NOT NULL,
    description varchar(180) NOT NULL,
    quantity numeric(8,2) NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_amount numeric(12,2) NOT NULL CHECK (unit_amount >= 0),
    line_total numeric(12,2) NOT NULL CHECK (line_total >= 0),
    FOREIGN KEY (invoice_id, establishment_id) REFERENCES invoices(id, establishment_id),
    FOREIGN KEY (fee_type_id, establishment_id) REFERENCES fee_types(id, establishment_id)
);
CREATE TABLE payments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    invoice_id uuid NOT NULL,
    receipt_number varchar(50) NOT NULL,
    amount numeric(12,2) NOT NULL CHECK (amount > 0),
    method payment_method NOT NULL,
    reference varchar(120),
    paid_at timestamptz NOT NULL DEFAULT now(),
    status payment_status NOT NULL DEFAULT 'confirmed',
    received_by uuid REFERENCES users(id),
    reversal_reason text,
    FOREIGN KEY (invoice_id, establishment_id) REFERENCES invoices(id, establishment_id),
    UNIQUE (establishment_id, receipt_number)
);
CREATE INDEX ix_payments_invoice ON payments(invoice_id, status);

-- Communication, documents, audit
CREATE TABLE announcements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    title varchar(180) NOT NULL,
    body text NOT NULL,
    audience_type varchar(30) NOT NULL,
    published_at timestamptz,
    created_by uuid REFERENCES users(id)
);
CREATE TABLE messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    sender_id uuid NOT NULL REFERENCES users(id),
    subject varchar(180),
    body text NOT NULL,
    sent_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE message_recipients (
    message_id uuid NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    recipient_id uuid NOT NULL REFERENCES users(id),
    read_at timestamptz,
    PRIMARY KEY (message_id, recipient_id)
);
CREATE TABLE notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    user_id uuid NOT NULL REFERENCES users(id),
    channel varchar(20) NOT NULL DEFAULT 'in_app',
    title varchar(180) NOT NULL,
    body text NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'queued',
    sent_at timestamptz,
    read_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    establishment_id uuid NOT NULL REFERENCES establishments(id),
    owner_type varchar(40) NOT NULL,
    owner_id uuid NOT NULL,
    original_name varchar(255) NOT NULL,
    storage_key text NOT NULL,
    mime_type varchar(120) NOT NULL,
    size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
    uploaded_by uuid REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE audit_logs (
    id bigserial PRIMARY KEY,
    establishment_id uuid REFERENCES establishments(id),
    user_id uuid REFERENCES users(id),
    action varchar(80) NOT NULL,
    entity_type varchar(80) NOT NULL,
    entity_id uuid,
    before_data jsonb,
    after_data jsonb,
    ip_address inet,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_entity ON audit_logs(entity_type, entity_id, created_at DESC);
CREATE INDEX ix_notifications_user ON notifications(user_id, created_at DESC);

-- Important: enforce score <= evaluation.max_score in application service or trigger.
-- Important: payment balance and invoice status must be updated transactionally.
-- Important: timetable overlap validation requires an exclusion constraint or service-level transaction.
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
