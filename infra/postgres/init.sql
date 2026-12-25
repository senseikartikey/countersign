CREATE DATABASE nessie;
CREATE DATABASE countersign;

-- Control plane: the owner runs migrations; the app logs in as a role that cannot rewrite its own audit log.
CREATE ROLE control LOGIN PASSWORD 'control-dev';
CREATE ROLE control_app LOGIN PASSWORD 'control-app-dev';
CREATE ROLE grafana_reader LOGIN PASSWORD 'grafana-reader-dev';
CREATE ROLE pipeline_run LOGIN PASSWORD 'pipeline-run-dev';
CREATE DATABASE control OWNER control;
