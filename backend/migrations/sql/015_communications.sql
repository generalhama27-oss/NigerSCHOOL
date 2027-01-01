CREATE TABLE dispatches(
 id uuid PRIMARY KEY, establishment_id uuid NOT NULL REFERENCES establishments(id),
 author uuid NOT NULL REFERENCES users(id), class_id uuid NOT NULL,
 module text NOT NULL CHECK(module IN ('assignments','messages','documents')),
 homework uuid, notice uuid, message uuid, guardian uuid,
 CHECK(num_nonnulls(homework,notice,message)=1 AND (message IS NULL)=(guardian IS NULL)),
 UNIQUE(id,establishment_id),
 FOREIGN KEY(class_id,establishment_id) REFERENCES school_classes(id,establishment_id),
 FOREIGN KEY(homework,establishment_id) REFERENCES assignments(id,establishment_id),
 FOREIGN KEY(notice,establishment_id) REFERENCES announcements(id,establishment_id),
 FOREIGN KEY(message,establishment_id) REFERENCES messages(id,establishment_id),
 FOREIGN KEY(guardian,establishment_id) REFERENCES parents(id,establishment_id));
CREATE TABLE dispatch_students(
 establishment_id uuid NOT NULL, dispatch uuid NOT NULL, student uuid NOT NULL,
 PRIMARY KEY(dispatch,student),
 FOREIGN KEY(dispatch,establishment_id) REFERENCES dispatches(id,establishment_id),
 FOREIGN KEY(student,establishment_id) REFERENCES students(id,establishment_id));
CREATE TABLE dispatch_replies(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), establishment_id uuid NOT NULL,
 dispatch uuid NOT NULL, author uuid NOT NULL REFERENCES users(id),
 body text NOT NULL CHECK(length(trim(body)) BETWEEN 1 AND 3000), sent timestamptz DEFAULT now(),
 FOREIGN KEY(dispatch,establishment_id) REFERENCES dispatches(id,establishment_id));
CREATE INDEX replies_thread ON dispatch_replies(dispatch,sent);
DO $$ DECLARE tab text; BEGIN
 FOREACH tab IN ARRAY ARRAY['dispatches','dispatch_students','dispatch_replies'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tab);
 EXECUTE format('CREATE POLICY local_school ON %I USING(establishment_id=tenant()) WITH CHECK(establishment_id=tenant())',tab);
 EXECUTE format('GRANT SELECT,INSERT ON %I TO ns_app',tab);
 END LOOP;
END $$;
CREATE VIEW dispatch_feed WITH (security_invoker=true) AS
 SELECT d.id,d.establishment_id school_id,d.author,u.username,d.class_id,c.name class_name,d.module,
 d.guardian,ds.student child_id,s.first_name,s.last_name,
 CASE WHEN d.homework IS NOT NULL THEN 'homework' WHEN d.message IS NOT NULL THEN 'message'
 WHEN d.module='documents' THEN 'document' ELSE 'notice' END kind,
 coalesce(h.title,n.title,m.subject) title, coalesce(h.instructions,n.body,m.body) body,
 coalesce(h.published_at,n.published_at,m.sent_at) published,h.due_at,ac.completed_at,
 f.original_name filename,
 coalesce((SELECT jsonb_agg(jsonb_build_object('body',r.body,'staff',r.author=d.author,'sent',r.sent) ORDER BY r.sent)
 FROM dispatch_replies r WHERE r.dispatch=d.id),'[]') replies
 FROM dispatches d JOIN dispatch_students ds ON ds.dispatch=d.id
 JOIN students s ON s.id=ds.student JOIN users u ON u.id=d.author
 JOIN school_classes c ON c.id=d.class_id JOIN academic_years y ON y.id=c.academic_year_id AND y.is_current
 JOIN enrollments en ON en.student_id=s.id AND en.class_id=c.id AND en.status='active'
 JOIN establishment_settings es ON es.establishment_id=d.establishment_id
 LEFT JOIN assignments h ON h.id=d.homework
 LEFT JOIN assignment_completions ac ON ac.assignment_id=h.id AND ac.student_id=s.id
 LEFT JOIN announcements n ON n.id=d.notice LEFT JOIN messages m ON m.id=d.message
 LEFT JOIN documents f ON f.owner_type='dispatch' AND f.owner_id=d.id
 WHERE (es.settings->'configuration'->'modules') ? d.module
 AND (f.id IS NULL OR (es.settings->'configuration'->'modules') ? 'documents');
GRANT SELECT ON dispatch_feed TO ns_app;

CREATE FUNCTION family_feed() RETURNS SETOF dispatch_feed LANGUAGE sql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
 SELECT v.* FROM dispatch_feed v WHERE EXISTS(
 SELECT FROM family_roster() f WHERE f.school_id=v.school_id AND f.child_id=v.child_id)
 AND (v.guardian IS NULL OR EXISTS(SELECT FROM parents p JOIN student_parents sp ON sp.parent_id=p.id
 WHERE p.id=v.guardian AND sp.student_id=v.child_id AND sp.is_legal_guardian AND p.status='active'
 AND coalesce(p.user_id,p.linked_user)=nullif(current_setting('app.user_id',true),'')::uuid))
$$;
CREATE FUNCTION family_action(item uuid,child uuid,reply text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
DECLARE v dispatch_feed;
BEGIN
 SELECT * INTO v FROM family_feed() WHERE id=item AND child_id=child;
 IF NOT FOUND THEN RETURN false; END IF;
 IF v.kind='homework' AND reply IS NULL THEN
 INSERT INTO assignment_completions(establishment_id,assignment_id,student_id)
 VALUES(v.school_id,item,child) ON CONFLICT DO NOTHING;
 ELSIF v.kind='message' AND reply IS NOT NULL THEN
 INSERT INTO dispatch_replies(establishment_id,dispatch,author,body)
 VALUES(v.school_id,item,current_setting('app.user_id')::uuid,reply);
 ELSE RETURN false; END IF;
 RETURN true;
END $$;
CREATE FUNCTION family_attachment(item uuid) RETURNS TABLE(content bytea,mime_type text)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT d.content,d.mime_type::text FROM documents d WHERE d.owner_type='dispatch' AND d.owner_id=item
 AND EXISTS(SELECT FROM family_feed() f WHERE f.id=item AND f.school_id=d.establishment_id)
$$;
REVOKE ALL ON FUNCTION family_feed(),family_action(uuid,uuid,text),family_attachment(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_feed(),family_action(uuid,uuid,text),family_attachment(uuid) TO ns_app;
