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
