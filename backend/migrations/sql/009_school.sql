ALTER TABLE students ADD COLUMN portrait bytea CHECK(octet_length(portrait)<=524288);
ALTER TABLE parents ADD COLUMN linked_user uuid REFERENCES users(id),
 ADD COLUMN invite_digest text UNIQUE, ADD COLUMN invite_until timestamptz,
 ADD CONSTRAINT single_identity CHECK (user_id IS NULL OR linked_user IS NULL);
CREATE UNIQUE INDEX parent_one_school_identity ON parents(establishment_id,coalesce(user_id,linked_user));
ALTER TABLE enrollments ADD COLUMN move_reason text, ADD COLUMN destination varchar(30),
 ADD COLUMN transfer_digest text UNIQUE, ADD COLUMN transfer_until timestamptz;
CREATE TABLE school_imports (
 establishment_id uuid REFERENCES establishments(id) NOT NULL,
 digest text NOT NULL, PRIMARY KEY(establishment_id,digest));
ALTER TABLE school_imports ENABLE ROW LEVEL SECURITY;
CREATE POLICY p_tenant ON school_imports USING (establishment_id=tenant()) WITH CHECK(establishment_id=tenant());
GRANT SELECT,INSERT ON school_imports TO ns_app;

-- Seuls ces points d'entrée délégués franchissent le cloisonnement des établissements.
CREATE FUNCTION family_claim(d text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public AS $$
DECLARE u uuid := nullif(current_setting('app.user_id',true),'')::uuid; p parents;
BEGIN
 IF NOT EXISTS (SELECT 1 FROM users a JOIN user_roles r ON r.user_id=a.id JOIN roles t ON t.id=r.role_id
    WHERE a.id=u AND a.is_active AND a.establishment_id=tenant() AND t.code='parent') THEN RETURN false; END IF;
 SELECT * INTO p FROM parents WHERE invite_digest=d AND invite_until>now() AND status='active'
    AND user_id IS NULL AND linked_user IS NULL FOR UPDATE;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE parents SET linked_user=u,invite_digest=NULL,invite_until=NULL WHERE id=p.id;
 INSERT INTO audit_logs(establishment_id,user_id,action,entity_type,entity_id)
 VALUES(p.establishment_id,u,'family_linked','parent',p.id);
 RETURN true;
END $$;

CREATE FUNCTION family_roster() RETURNS TABLE(school_id uuid,school_name text,child_id uuid,
 first_name text,last_name text,matricule text,class_name text,year_label text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT a.id,a.name::text,s.id,s.first_name::text,s.last_name::text,s.matricule::text,c.name::text,y.label::text
 FROM users u JOIN parents p ON coalesce(p.user_id,p.linked_user)=u.id
 JOIN establishments a ON a.id=p.establishment_id
 JOIN student_parents sp ON sp.parent_id=p.id AND sp.establishment_id=a.id
 JOIN students s ON s.id=sp.student_id AND s.establishment_id=a.id
 LEFT JOIN academic_years y ON y.establishment_id=a.id AND y.is_current
 LEFT JOIN enrollments e ON e.student_id=s.id AND e.academic_year_id=y.id AND e.status='active'
 LEFT JOIN school_classes c ON c.id=e.class_id
 WHERE u.id=nullif(current_setting('app.user_id',true),'')::uuid AND u.establishment_id=tenant()
 AND u.is_active AND p.status='active' AND a.status='active' AND sp.is_legal_guardian
 AND EXISTS(SELECT 1 FROM user_roles r JOIN roles t ON t.id=r.role_id WHERE r.user_id=u.id AND t.code='parent')
 ORDER BY a.name,s.last_name,s.first_name
$$;

CREATE FUNCTION receive_transfer(d text, target uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public AS $$
DECLARE u uuid := nullif(current_setting('app.user_id',true),'')::uuid; source enrollments;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM users a JOIN user_roles r ON r.user_id=a.id JOIN roles t ON t.id=r.role_id
   WHERE a.id=u AND a.is_active AND a.establishment_id=tenant() AND t.code='secretariat') THEN RETURN false; END IF;
 SELECT e.* INTO source FROM enrollments e JOIN students s ON s.id=e.student_id
 JOIN establishments dest ON dest.code=e.destination AND dest.id=tenant() AND dest.id<>e.establishment_id
 JOIN students t ON t.establishment_id=dest.id AND t.id=target
 JOIN enrollments v ON v.student_id=t.id AND v.status='active'
 JOIN academic_years y ON y.id=e.academic_year_id AND y.status='active'
 JOIN academic_years z ON z.id=v.academic_year_id AND z.start_date<=y.end_date AND z.end_date>=y.start_date
 WHERE e.transfer_digest=d AND e.transfer_until>now() AND e.status='active'
 AND lower(t.first_name)=lower(s.first_name) AND lower(t.last_name)=lower(s.last_name)
 AND t.birth_date IS NOT DISTINCT FROM s.birth_date FOR UPDATE OF e,v FOR SHARE OF y,z;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE enrollments SET status='transferred',transfer_digest=NULL,transfer_until=NULL WHERE id=source.id;
 INSERT INTO audit_logs(establishment_id,action,entity_type,entity_id)
 VALUES(source.establishment_id,'transfer_confirmed','enrollment',source.id);
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION family_claim(text),family_roster(),receive_transfer(text,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_claim(text),family_roster(),receive_transfer(text,uuid) TO ns_app;

-- Une réinitialisation par un tiers ne doit pas transférer les accès aux autres écoles.
CREATE FUNCTION invalidate_family_links() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public AS $$
BEGIN
 IF NEW.must_change_password AND NEW.password_hash IS DISTINCT FROM OLD.password_hash THEN
    UPDATE parents SET linked_user=NULL WHERE linked_user=NEW.id;
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION invalidate_family_links() FROM PUBLIC;
CREATE TRIGGER reset_family AFTER UPDATE OF password_hash ON users FOR EACH ROW EXECUTE FUNCTION invalidate_family_links();
