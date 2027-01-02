ALTER TABLE establishment_settings ADD COLUMN login_key uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE;

CREATE FUNCTION login_identity(k uuid) RETURNS jsonb
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT jsonb_strip_nulls(jsonb_build_object('name',e.name,
   'color', settings #> '{configuration,color}', 'accent', settings #> '{configuration,accent}',
   'logo', settings #> '{configuration,logo}', 'motto', settings #> '{configuration,motto}',
   'white_label', settings #> '{configuration,white_label}'))
 FROM public.establishment_settings s JOIN public.establishments e ON e.id=s.establishment_id
 WHERE s.login_key=k
$$;

CREATE TABLE demo_previews (
 establishment_id uuid PRIMARY KEY REFERENCES establishments(id) ON DELETE CASCADE,
 digest text NOT NULL UNIQUE, pdf bytea NOT NULL,
 expires timestamptz NOT NULL DEFAULT (now()+interval '180 seconds')
);
ALTER TABLE demo_previews ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_school ON demo_previews USING (establishment_id=tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON demo_previews TO ns_app;

CREATE FUNCTION read_specimen(k text) RETURNS bytea
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT pdf FROM public.demo_previews WHERE digest=k AND expires>statement_timestamp()
$$;
REVOKE ALL ON FUNCTION login_identity(uuid),read_specimen(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION login_identity(uuid),read_specimen(text) TO ns_app;
