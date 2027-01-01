-- Rester dans le périmètre exact des bulletins téléchargeables par ce parent.
CREATE FUNCTION family_marks() RETURNS TABLE(
 id uuid,child_id uuid,school_id uuid,school_year text,period text,version integer,
 average numeric,scale numeric,position_in_class integer,decision text)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT f.id,f.child_id,f.school_id,f.year,f.period,f.version,
 r.general_average,g.scale_max,r.class_rank,r.decision::text
 FROM family_cards() f JOIN report_cards r ON r.id=f.id
 JOIN grading_schemes g ON g.id=r.grading_scheme_id
$$;
REVOKE ALL ON FUNCTION family_marks() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_marks() TO ns_app;
