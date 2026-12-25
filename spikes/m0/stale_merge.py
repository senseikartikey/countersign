"""Does Nessie's expected hash stop a merge when main moved on an unrelated table?"""
import nessie
from duck_branch_con import con

for b in list(nessie.branches()):
    if b != "main": nessie.delete(b)
m = con("main")
m.sql("CREATE TABLE IF NOT EXISTS lake.spike.other AS SELECT 0 AS n")
base = nessie.head("main")
nessie.create("inc-2")
con("inc-2").sql("INSERT INTO lake.spike.t VALUES (3, 'verified')")
con("main").sql("INSERT INTO lake.spike.other VALUES (1)")     # unrelated change lands on main
try:
    r = nessie.merge("inc-2", expected=base)
    print("RESULT: accepted although main moved. applied =", r["wasApplied"])
except Exception as e:
    print("RESULT: refused:", str(e)[:200])
nessie.assign("main", base); nessie.delete("inc-2")
