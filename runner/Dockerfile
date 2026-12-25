# Runs an untrusted dbt project. At run time it gets no network, no credentials and a read-only filesystem (ADR 0001).
FROM python:3.12-slim
RUN pip install --no-cache-dir dbt-oss==2.0.15
RUN useradd -m -u 10001 runner
USER runner
ENV DO_NOT_TRACK=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false
# dbt fetches its DuckDB driver on first use. Do it now, because the real run is offline.
RUN mkdir -p /tmp/w/models && cd /tmp/w && echo 'select 1 as x' > models/a.sql \
 && printf 'name: w\nversion: "1.0"\nprofile: w\n' > dbt_project.yml \
 && printf 'w: {target: d, outputs: {d: {type: duckdb, path: /tmp/w/w.duckdb, schema: main}}}\n' > profiles.yml \
 && dbt run --profiles-dir . && rm -rf /tmp/w
ENTRYPOINT ["dbt"]
