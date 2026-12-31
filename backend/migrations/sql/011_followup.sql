ALTER TABLE documents ADD COLUMN content bytea,
 ADD CONSTRAINT ck_content_size CHECK(content IS NULL OR octet_length(content)=size_bytes);
CREATE INDEX document_owner ON documents(establishment_id,owner_type,owner_id);

-- Une notification par responsable et appel. Une correction remet le message en non lu.
CREATE TABLE attendance_alerts(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 establishment_id uuid NOT NULL REFERENCES establishments(id),
 attendance_id uuid NOT NULL REFERENCES attendance_records(id) ON DELETE CASCADE,
 parent_id uuid NOT NULL REFERENCES parents(id) ON DELETE CASCADE,
 recipient uuid NOT NULL REFERENCES users(id),
 changed_at timestamptz NOT NULL DEFAULT now(), read_at timestamptz,
 UNIQUE(attendance_id,parent_id,recipient)
);
CREATE INDEX alert_recipient ON attendance_alerts(recipient,changed_at DESC);
ALTER TABLE attendance_alerts ENABLE ROW LEVEL SECURITY;
CREATE POLICY alert_school ON attendance_alerts USING(establishment_id=tenant()) WITH CHECK(establishment_id=tenant());

CREATE FUNCTION attendance_changed() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public AS $$
BEGIN
 IF TG_OP='UPDATE' AND (OLD.status,OLD.minutes_late,OLD.justification_status)
    IS NOT DISTINCT FROM (NEW.status,NEW.minutes_late,NEW.justification_status) THEN RETURN NEW; END IF;
 IF NEW.status='present' THEN
   UPDATE attendance_alerts SET changed_at=now(),read_at=NULL WHERE attendance_id=NEW.id;
 ELSE
   INSERT INTO attendance_alerts(establishment_id,attendance_id,parent_id,recipient)
   SELECT NEW.establishment_id,NEW.id,p.id,coalesce(p.user_id,p.linked_user)
   FROM student_parents sp JOIN parents p ON p.id=sp.parent_id AND p.establishment_id=sp.establishment_id
   WHERE sp.student_id=NEW.student_id AND sp.establishment_id=NEW.establishment_id AND sp.is_legal_guardian
     AND sp.receives_notifications AND p.status='active' AND coalesce(p.user_id,p.linked_user) IS NOT NULL
   ON CONFLICT(attendance_id,parent_id,recipient) DO UPDATE SET changed_at=now(),read_at=NULL;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER notify_attendance AFTER INSERT OR UPDATE ON attendance_records
 FOR EACH ROW EXECUTE FUNCTION attendance_changed();

CREATE FUNCTION family_alerts() RETURNS TABLE(id uuid, school_id uuid, child_id uuid, day date,
 state text, minutes smallint, decision text, lesson time, changed_at timestamptz, read_at timestamptz)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT n.id,n.establishment_id,r.student_id,r.attendance_date,r.status::text,r.minutes_late,
 r.justification_status::text,b.start_time,n.changed_at,n.read_at
 FROM attendance_alerts n JOIN attendance_records r ON r.id=n.attendance_id AND r.establishment_id=n.establishment_id
 JOIN family_roster() f ON f.school_id=n.establishment_id AND f.child_id=r.student_id
 JOIN parents p ON p.id=n.parent_id AND p.establishment_id=n.establishment_id AND coalesce(p.user_id,p.linked_user)=n.recipient
 JOIN student_parents sp ON sp.parent_id=p.id AND sp.student_id=r.student_id
 LEFT JOIN timetable_slots b ON b.id=r.slot_id
 WHERE n.recipient=nullif(current_setting('app.user_id',true),'')::uuid
 AND sp.receives_notifications AND sp.is_legal_guardian ORDER BY n.changed_at DESC,n.id
$$;
CREATE FUNCTION read_family_alert(target uuid) RETURNS boolean LANGUAGE sql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
 UPDATE attendance_alerts SET read_at=coalesce(read_at,now()) WHERE id=target
 AND EXISTS(SELECT 1 FROM family_alerts() f WHERE f.id=target) RETURNING true
$$;
REVOKE ALL ON FUNCTION attendance_changed(),family_alerts(),read_family_alert(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_alerts(),read_family_alert(uuid) TO ns_app;
