CREATE FUNCTION family_identity(target uuid) RETURNS jsonb
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT jsonb_strip_nulls(jsonb_build_object(
   'color', settings #> '{configuration,color}',
   'accent', settings #> '{configuration,accent}',
   'logo', settings #> '{configuration,logo}',
   'motto', settings #> '{configuration,motto}',
   'white_label', settings #> '{configuration,white_label}'))
 FROM public.establishment_settings
 WHERE establishment_id=target AND EXISTS (
   SELECT 1 FROM public.family_roster() f WHERE f.school_id=target)
$$;
REVOKE ALL ON FUNCTION family_identity(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_identity(uuid) TO ns_app;
