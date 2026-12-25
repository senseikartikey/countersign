"""Snapshot a branch -> run dbt with no network -> publish every table in one commit."""
import pathlib, shutil, subprocess, duckdb, requests
import nessie
from duck_branch_con import con

here = pathlib.Path(__file__).parent
work = here / "work"; shutil.rmtree(work, ignore_errors=True); work.mkdir()
work.chmod(0o777)
for b in list(nessie.branches()):
    if b != "main": nessie.delete(b)
nessie.create("inc-4")

# 1. snapshot. The storage version keeps the file readable by dbt's older DuckDB.
c = con("inc-4")
f = work / "wh.duckdb"
c.sql(f"ATTACH '{f}' AS wh (STORAGE_VERSION 'v1.5.0')")
c.sql("CREATE SCHEMA wh.bronze; CREATE TABLE wh.bronze.t AS SELECT * FROM lake.spike.t")
c.sql("DETACH wh"); f.chmod(0o666)

# 2. untrusted code: no network, read-only project, no credentials in the environment
p = subprocess.run(["docker", "run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL", "--memory", "1g",
    "--tmpfs", "/tmp", "--tmpfs", "/home/runner/.dbt:mode=1777", "-e", "WAREHOUSE_FILE=/work/wh.duckdb", "-v", f"{here/'dbt'}:/project:ro", "-v", f"{work}:/work",
    "-w", "/project", "countersign-dbt-spike", "run", "--profiles-dir", ".", "--target-path", "/work/target", "--log-path", "/work/logs"],
    capture_output=True, text=True)
print(p.stdout[-700:], p.stderr[-500:]); assert p.returncode == 0

# 3. publish: write each table to a temporary branch, then merge it as ONE commit.
#    (DuckDB cannot create several Iceberg tables atomically; a Nessie merge can.)
def publish(branch, tables):
    tmp = f"{branch}-pub"
    base = nessie.head(branch)
    nessie.create(tmp, source=branch)
    c = con(tmp); c.sql(f"ATTACH '{f}' AS wh (READ_ONLY)")
    c.sql("CREATE SCHEMA IF NOT EXISTS lake.gold")
    for t in tables:
        c.sql(f"DROP TABLE IF EXISTS lake.gold.{t}")
        c.sql(f"CREATE TABLE lake.gold.{t} AS SELECT * FROM wh.gold.{t}")
    nessie.merge(tmp, into=branch, expected=base)
    nessie.delete(tmp)
    log = requests.get(f"{nessie.API}/trees/{branch}@{nessie.head(branch)}/history", params={"max-records": 20}).json()["logEntries"]
    return [e["commitMeta"]["hash"] for e in log].index(base)

main0 = nessie.head("main")
print("first publish, commits added:", publish("inc-4", ("stg", "agg")))
print("republish, commits added    :", publish("inc-4", ("stg", "agg")))
print("gold on branch:", con("inc-4").sql("SELECT * FROM lake.gold.agg").fetchall())
print("main untouched:", nessie.head("main") == main0)

# A drop on a branch must not delete files that main still points to.
nessie.merge("inc-4", into="main", expected=main0)
want = con("main").sql("SELECT * FROM lake.gold.agg").fetchall()
nessie.create("inc-5"); x = con("inc-5"); x.sql("DROP TABLE lake.gold.agg"); x.close()
print("main survives a drop on a branch:", con("main").sql("SELECT * FROM lake.gold.agg").fetchall() == want)
nessie.assign("main", main0)
print("rollback leaves main at base    :", nessie.head("main") == main0)
