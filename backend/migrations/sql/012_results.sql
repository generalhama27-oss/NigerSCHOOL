CREATE TABLE result_sheets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 establishment_id uuid NOT NULL REFERENCES establishments(id),
 lesson uuid NOT NULL, period uuid NOT NULL, evaluation uuid UNIQUE, skill uuid,
 assessed_on date NOT NULL, stage grade_status NOT NULL DEFAULT 'draft',
 author uuid NOT NULL REFERENCES users(id), reviewer uuid REFERENCES users(id),
 proposal jsonb, reason varchar(60), feedback text,
 CHECK ((evaluation IS NULL) <> (skill IS NULL)),
 UNIQUE(lesson,period,skill),
 FOREIGN KEY(lesson,establishment_id) REFERENCES teaching_assignments(id,establishment_id),
 FOREIGN KEY(period,establishment_id) REFERENCES academic_periods(id,establishment_id),
 FOREIGN KEY(evaluation,establishment_id) REFERENCES evaluations(id,establishment_id),
 FOREIGN KEY(skill,establishment_id) REFERENCES competencies(id,establishment_id)
);
ALTER TABLE result_sheets ENABLE ROW LEVEL SECURITY;
CREATE POLICY result_school ON result_sheets USING(establishment_id=tenant()) WITH CHECK(establishment_id=tenant());
GRANT SELECT,INSERT,UPDATE ON result_sheets TO ns_app;
ALTER TABLE competency_assessments ADD COLUMN sheet_id uuid REFERENCES result_sheets(id);
ALTER TABLE report_cards ADD COLUMN pdf_data bytea, ADD COLUMN class_id uuid REFERENCES school_classes(id),
 ALTER COLUMN general_average TYPE numeric(9,4);
ALTER TABLE report_card_lines ALTER COLUMN average TYPE numeric(9,4), ALTER COLUMN label TYPE text;

-- Le PDF publié est figé et le lien légal est revérifié à chaque téléchargement.
CREATE FUNCTION family_cards() RETURNS TABLE(id uuid,child_id uuid,school_id uuid,year text,period text,version integer)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT r.id,r.student_id,r.establishment_id,y.label::text,p.name::text,r.version
 FROM report_cards r JOIN family_roster() f ON f.school_id=r.establishment_id AND f.child_id=r.student_id
 JOIN academic_years y ON y.id=r.academic_year_id JOIN academic_periods p ON p.id=r.academic_period_id
 WHERE r.status='published' AND r.pdf_data IS NOT NULL ORDER BY r.published_at DESC
$$;
CREATE FUNCTION family_pdf(target uuid) RETURNS bytea LANGUAGE sql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
 SELECT r.pdf_data FROM family_cards() f JOIN report_cards r ON f.id=r.id WHERE f.id=target
$$;
REVOKE ALL ON FUNCTION family_cards(),family_pdf(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_cards(),family_pdf(uuid) TO ns_app;
