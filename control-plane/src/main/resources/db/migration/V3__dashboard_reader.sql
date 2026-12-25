-- The dashboard may look and nothing else. The role comes from infra/postgres/init.sql; without it there is nothing to grant.
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_reader') THEN
    GRANT USAGE ON SCHEMA public TO grafana_reader;
    GRANT SELECT ON incident, proposal, verdict, decision, audit_event TO grafana_reader;
  END IF;
END $$;
