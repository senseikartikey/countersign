FROM python:3.12-slim
RUN pip install --no-cache-dir dbt-oss==2.0.15
RUN useradd -m runner
USER runner
ENV DO_NOT_TRACK=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false
# dbt downloads its DuckDB driver on first use. Do that now, because the real run has no network.
RUN mkdir -p /tmp/w/models && cd /tmp/w && echo 'select 1 as x' > models/a.sql \
 && printf 'name: w\nversion: "1.0"\nprofile: w\n' > dbt_project.yml \
 && printf 'w: {target: d, outputs: {d: {type: duckdb, path: /tmp/w/w.duckdb, schema: main}}}\n' > profiles.yml \
 && dbt run --profiles-dir . && rm -rf /tmp/w
ENTRYPOINT ["dbt"]
