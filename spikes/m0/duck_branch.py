"""Can DuckDB write to one Nessie branch without touching main?"""
import nessie
from duck_branch_con import con

for b in list(nessie.branches()):
    if b != "main": nessie.delete(b)
m = con("main")
m.sql("CREATE SCHEMA IF NOT EXISTS lake.spike")
m.sql("DROP TABLE IF EXISTS lake.spike.t")
m.sql("CREATE TABLE lake.spike.t AS SELECT 1 AS id, 'main' AS src")
base = nessie.head("main")
nessie.create("inc-1")
b = con("inc-1")
b.sql("INSERT INTO lake.spike.t VALUES (2, 'branch')")
b.sql("UPDATE lake.spike.t SET src='edited' WHERE id=1")
print("branch:", con("inc-1").sql("SELECT * FROM lake.spike.t ORDER BY id").fetchall())
print("main  :", con("main").sql("SELECT * FROM lake.spike.t ORDER BY id").fetchall())
assert nessie.head("main") == base, "main moved!"
r = nessie.merge("inc-1", expected=base)
print("merge applied:", r["wasApplied"], "| main now:", con("main").sql("SELECT * FROM lake.spike.t ORDER BY id").fetchall())
nessie.assign("main", base)
print("rolled back   :", con("main").sql("SELECT * FROM lake.spike.t ORDER BY id").fetchall())
try:
    m.sql("INSERT INTO lake.spike.t VALUES (9,'moved')")
    nessie.merge("inc-1", expected=base); print("STALE MERGE ACCEPTED")
except Exception as e: print("stale merge refused:", str(e)[:260])
