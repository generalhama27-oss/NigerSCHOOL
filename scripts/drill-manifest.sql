SET timezone = 'UTC';
SELECT format(
  'SELECT %L, count(*), md5(coalesce(string_agg(md5(to_jsonb(t)::text), '''' ORDER BY md5(to_jsonb(t)::text)), '''')) FROM public.%I t',
  tablename, tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
