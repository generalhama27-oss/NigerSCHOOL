ALTER TABLE teachers ADD COLUMN full_name varchar(150);
ALTER TABLE staff ADD COLUMN full_name varchar(150);
ALTER TABLE attendance_records ADD COLUMN minutes_late smallint CHECK(minutes_late BETWEEN 1 AND 720),
 ADD COLUMN slot_id uuid REFERENCES timetable_slots(id);
CREATE INDEX attendance_by_class ON attendance_records(establishment_id,class_id,attendance_date);
CREATE OR REPLACE FUNCTION teacher_teaches_class(u uuid, c uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
 SELECT EXISTS (SELECT 1 FROM teaching_assignments a JOIN teachers t ON t.id=a.teacher_id
 JOIN academic_years y ON y.id=a.academic_year_id JOIN subjects s ON s.id=a.subject_id
 WHERE t.user_id=u AND a.class_id=c AND y.is_current AND t.status='active'
 AND a.status='active' AND s.status='active')
$$;

-- Les anciens créneaux restent liés aux appels, sans bloquer un nouvel horaire.
ALTER TABLE timetable_slots ADD COLUMN archived boolean NOT NULL DEFAULT false,
 DROP CONSTRAINT no_teacher_overlap, DROP CONSTRAINT no_class_overlap, DROP CONSTRAINT no_room_overlap;
ALTER TABLE timetable_slots
 ADD CONSTRAINT no_teacher_overlap EXCLUDE USING gist (academic_year_id WITH =, teacher_id WITH =, day_of_week WITH =, timerange(start_time,end_time) WITH &&) WHERE (NOT archived),
 ADD CONSTRAINT no_class_overlap EXCLUDE USING gist (academic_year_id WITH =, class_id WITH =, day_of_week WITH =, timerange(start_time,end_time) WITH &&) WHERE (NOT archived),
 ADD CONSTRAINT no_room_overlap EXCLUDE USING gist (academic_year_id WITH =, room_id WITH =, day_of_week WITH =, timerange(start_time,end_time) WITH &&) WHERE (NOT archived);
