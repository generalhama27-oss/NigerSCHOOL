ALTER TABLE assignments ADD COLUMN is_test boolean NOT NULL DEFAULT false;
CREATE TABLE dispatch_reads(
 dispatch uuid NOT NULL, student uuid NOT NULL, reader uuid NOT NULL REFERENCES users(id),
 establishment_id uuid NOT NULL, read_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(dispatch,student,reader),
 FOREIGN KEY(dispatch,student) REFERENCES dispatch_students(dispatch,student),
 FOREIGN KEY(dispatch,establishment_id) REFERENCES dispatches(id,establishment_id));
ALTER TABLE dispatch_reads ENABLE ROW LEVEL SECURITY;
CREATE POLICY local_reads ON dispatch_reads USING(establishment_id=tenant()) WITH CHECK(establishment_id=tenant());
GRANT SELECT,INSERT,UPDATE ON dispatch_reads TO ns_app;

CREATE OR REPLACE VIEW dispatch_feed WITH (security_invoker=true) AS
 SELECT d.id,d.establishment_id school_id,d.author,u.username,d.class_id,c.name class_name,d.module,
 d.guardian,ds.student child_id,s.first_name,s.last_name,
 CASE WHEN h.is_test THEN 'test' WHEN d.homework IS NOT NULL THEN 'homework' WHEN d.message IS NOT NULL THEN 'message'
 WHEN d.module='documents' THEN 'document' ELSE 'notice' END kind,
 coalesce(h.title,n.title,m.subject) title, coalesce(h.instructions,n.body,m.body) body,
 coalesce(h.published_at,n.published_at,m.sent_at) published,h.due_at,ac.completed_at,
 f.original_name filename,
 coalesce((SELECT jsonb_agg(jsonb_build_object('body',r.body,'staff',r.author=d.author,'sent',r.sent) ORDER BY r.sent)
 FROM dispatch_replies r WHERE r.dispatch=d.id),'[]') replies,
 sub.name AS subject, period.name AS period,
 (SELECT max(rr.read_at) FROM dispatch_reads rr WHERE rr.dispatch=d.id AND rr.student=s.id
 AND rr.reader=nullif(current_setting('app.user_id',true),'')::uuid) AS read_at,
 (SELECT max(rr.read_at) FROM dispatch_reads rr WHERE rr.dispatch=d.id AND rr.student=s.id AND rr.reader<>d.author) AS family_read,
 (SELECT max(rr.read_at) FROM dispatch_reads rr WHERE rr.dispatch=d.id AND rr.student=s.id AND rr.reader=d.author) AS staff_read,
 (SELECT max(r.sent) FROM dispatch_replies r WHERE r.dispatch=d.id AND r.author=d.author) AS staff_reply,
 (SELECT max(r.sent) FROM dispatch_replies r WHERE r.dispatch=d.id AND r.author<>d.author) AS family_reply
 FROM dispatches d JOIN dispatch_students ds ON ds.dispatch=d.id
 JOIN students s ON s.id=ds.student JOIN users u ON u.id=d.author
 JOIN school_classes c ON c.id=d.class_id JOIN academic_years y ON y.id=c.academic_year_id AND y.is_current
 JOIN enrollments en ON en.student_id=s.id AND en.class_id=c.id AND en.status='active'
 JOIN establishment_settings es ON es.establishment_id=d.establishment_id
 LEFT JOIN assignments h ON h.id=d.homework
 LEFT JOIN announcements n ON n.id=d.notice LEFT JOIN messages m ON m.id=d.message
 LEFT JOIN teaching_assignments lesson ON lesson.id=h.teaching_assignment_id
 LEFT JOIN subjects sub ON sub.id=lesson.subject_id
 JOIN levels lev ON lev.id=c.level_id
 LEFT JOIN LATERAL (SELECT p.name FROM academic_periods p WHERE p.academic_year_id=y.id
 AND (p.cycle_id=lev.cycle_id OR p.cycle_id IS NULL)
 AND (coalesce(h.due_at,n.published_at,m.sent_at) AT TIME ZONE 'Africa/Niamey')::date BETWEEN p.start_date AND p.end_date
 ORDER BY p.cycle_id NULLS LAST,p.sequence_no LIMIT 1) period ON true
 LEFT JOIN assignment_completions ac ON ac.assignment_id=h.id AND ac.student_id=s.id
 LEFT JOIN documents f ON f.owner_type='dispatch' AND f.owner_id=d.id
 WHERE (es.settings->'configuration'->'modules') ? d.module
 AND (f.id IS NULL OR (es.settings->'configuration'->'modules') ? 'documents');
CREATE FUNCTION family_read(item uuid,child uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
BEGIN
 INSERT INTO dispatch_reads(dispatch,student,reader,establishment_id)
 SELECT item,child,current_setting('app.user_id')::uuid,v.school_id FROM family_feed() v
 WHERE v.id=item AND v.child_id=child
 ON CONFLICT(dispatch,student,reader) DO UPDATE SET read_at=now();
 RETURN FOUND;
END $$;

CREATE TABLE paper_requests(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL,
 student uuid NOT NULL, requester uuid NOT NULL REFERENCES users(id), description text NOT NULL
 CHECK(length(trim(description)) BETWEEN 2 AND 600), created timestamptz NOT NULL DEFAULT now(),
 status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','processing','ready','refused')),
 note text, handled_by uuid REFERENCES users(id), updated timestamptz, seen timestamptz,
 FOREIGN KEY(student,establishment_id) REFERENCES students(id,establishment_id));
ALTER TABLE paper_requests ENABLE ROW LEVEL SECURITY;
CREATE POLICY local_papers ON paper_requests USING(establishment_id=tenant()) WITH CHECK(establishment_id=tenant());
GRANT SELECT,INSERT,UPDATE ON paper_requests TO ns_app;
CREATE INDEX papers_school ON paper_requests(establishment_id,created);
CREATE INDEX papers_requester ON paper_requests(requester);
CREATE FUNCTION paper_children() RETURNS TABLE(school_id uuid, child_id uuid)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT DISTINCT f.school_id,f.child_id FROM family_roster() f JOIN establishment_settings es ON es.establishment_id=f.school_id
 WHERE (es.settings->'configuration'->'modules') ? 'documents'
$$;
CREATE FUNCTION ask_paper(child uuid,reason text) RETURNS uuid LANGUAGE sql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
 INSERT INTO paper_requests(establishment_id,student,requester,description)
 SELECT school_id,child_id,current_setting('app.user_id')::uuid,reason FROM paper_children()
 WHERE child_id=child RETURNING id
$$;
CREATE FUNCTION family_papers() RETURNS SETOF paper_requests LANGUAGE sql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
 SELECT p.* FROM paper_requests p JOIN paper_children() c ON c.child_id=p.student AND c.school_id=p.establishment_id
 WHERE p.requester=current_setting('app.user_id')::uuid
$$;
CREATE FUNCTION see_paper(item uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
BEGIN
 UPDATE paper_requests SET seen=now() WHERE id=item AND EXISTS(SELECT FROM family_papers() p WHERE p.id=item);
 RETURN FOUND;
END $$;
CREATE FUNCTION family_paper_file(item uuid) RETURNS TABLE(content bytea,mime_type text)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT d.content,d.mime_type::text FROM documents d JOIN family_papers() p
 ON p.id=d.owner_id AND d.establishment_id=p.establishment_id
 WHERE p.id=item AND d.owner_type='paper' AND p.status='ready'
$$;
REVOKE ALL ON FUNCTION family_read(uuid,uuid),paper_children(),ask_paper(uuid,text),family_papers(),see_paper(uuid),family_paper_file(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_read(uuid,uuid),paper_children(),ask_paper(uuid,text),family_papers(),see_paper(uuid),family_paper_file(uuid) TO ns_app;
