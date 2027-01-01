CREATE TABLE cycle_reviewers(
 establishment_id uuid NOT NULL REFERENCES establishments(id),
 user_id uuid NOT NULL REFERENCES users(id),
 cycle_id uuid NOT NULL,
 FOREIGN KEY(cycle_id,establishment_id) REFERENCES cycles(id,establishment_id),
 PRIMARY KEY(user_id,cycle_id));
ALTER TABLE cycle_reviewers ENABLE ROW LEVEL SECURITY;
CREATE POLICY reviewer_school ON cycle_reviewers USING(establishment_id=tenant()) WITH CHECK(establishment_id=tenant());
CREATE TRIGGER reviewer_scope BEFORE INSERT OR UPDATE ON cycle_reviewers FOR EACH ROW EXECUTE FUNCTION check_user_scope('user_id');
GRANT SELECT,INSERT,DELETE ON cycle_reviewers TO ns_app;

-- Les deux comptes pédagogiques fictifs commencent avec les cycles de leur école.
INSERT INTO cycle_reviewers
 SELECT c.establishment_id,u.id,c.id FROM cycles c JOIN users u ON u.establishment_id=c.establishment_id
 JOIN establishments e ON e.id=c.establishment_id JOIN establishment_settings s ON s.establishment_id=e.id
 WHERE s.settings->>'demo'='true' AND e.code IN ('DEMO-A','DEMO-B') AND u.username=lower(e.code)||'.cycle_manager';

CREATE FUNCTION reviews_cycle(uid uuid,cycle uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
 SELECT EXISTS(SELECT 1 FROM cycle_reviewers cr JOIN user_roles ur ON ur.user_id=cr.user_id
 JOIN roles r ON ur.role_id=r.id WHERE cr.cycle_id=cycle AND cr.user_id=uid AND r.code='cycle_manager'
 AND cr.establishment_id=tenant())
$$;

ALTER TABLE grades ALTER COLUMN score DROP NOT NULL, ADD COLUMN exception varchar(8),
 ADD CHECK ((exception IS NULL AND score IS NOT NULL) OR (exception IS NOT NULL AND exception IN ('absent','exempt') AND score IS NULL));
ALTER TABLE competency_assessments ALTER COLUMN level DROP NOT NULL, ADD COLUMN exception varchar(8),
 ADD CHECK ((exception IS NULL AND level IS NOT NULL) OR (exception IS NOT NULL AND exception IN ('absent','exempt') AND level IS NULL));
ALTER TABLE report_cards ADD COLUMN source_cards uuid[], ADD COLUMN ranked_count integer;
CREATE INDEX reports_by_class ON report_cards(class_id,academic_period_id,student_id,version DESC);
CREATE OR REPLACE FUNCTION family_cards() RETURNS TABLE(id uuid,child_id uuid,school_id uuid,year text,period text,version integer)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT r.id,r.student_id,r.establishment_id,y.label::text,coalesce(p.name::text,'Annuel'),r.version
 FROM report_cards r JOIN family_roster() f ON f.school_id=r.establishment_id AND f.child_id=r.student_id
 JOIN academic_years y ON y.id=r.academic_year_id LEFT JOIN academic_periods p ON p.id=r.academic_period_id
 WHERE r.status='published' AND r.pdf_data IS NOT NULL ORDER BY r.published_at DESC
$$;
