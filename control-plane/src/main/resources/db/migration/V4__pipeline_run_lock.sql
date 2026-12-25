-- A pipeline run takes the same lock as a merge. It only ever inserts, and takes the insert back when it is done.
-- The role comes from infra/postgres/init.sql; without it there is nothing to grant.
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pipeline_run') THEN
    GRANT USAGE ON SCHEMA public TO pipeline_run;
    GRANT SELECT, INSERT ON pipeline_lock TO pipeline_run;
  END IF;
END $$;
