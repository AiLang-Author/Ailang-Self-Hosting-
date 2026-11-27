# TEMP objects sharing names with main-schema objects, against sqlite3.
# usage: shadow.py SFR
import sqlite3, subprocess, sys, os
SFR = sys.argv[1]
st = [
 "create table res(k, v)",
 "create table t(a)", "insert into t values (1), (2)", "create index ti on t(a)",
 "create temp table t(b)", "insert into t values (10)",
 "insert into res select 'q1', group_concat(b) from t",
 "insert into res select 'q2', group_concat(a) from main.t",
 "insert into main.t values (3)",
 "insert into res select 'q3', group_concat(a) from main.t",
 "insert into res select 'q4', group_concat(b) from temp.t",
 "insert into res select 'q5', group_concat(type || ':' || name || ':' || tbl_name, ',') from sqlite_master",
 "insert into res select 'q6', group_concat(type || ':' || name || ':' || tbl_name, ',') from sqlite_temp_master",
 "drop table t",
 "insert into res select 'q7', group_concat(a) from t",
 "create temp view t as select 99 as z",
 "insert into res select 'q8', group_concat(z) from t",
 "insert into res select 'q9', count(*) from main.t",
 "drop view t",
 "insert into res select 'q10', group_concat(a) from t",
 "create temp table w(x)", "insert into w values ('tw')",
 "create table w(y)", "insert into main.w values ('mw')",
 "insert into res select 'q11', (select group_concat(x) from w) || '/' || (select group_concat(y) from main.w)",
 "create table u(a)", "insert into u values (5)",
 "begin", "create temp table u(b)", "insert into u values (6)", "rollback",
 "insert into u values (7)",
 "insert into res select 'q12', group_concat(a) from u",
 "begin", "create temp table u(b)", "insert into main.u values (8)", "commit",
 "insert into res select 'q13', (select count(*) from u) || '/' || (select group_concat(a) from main.u)",
 "update main.u set a = a + 100 where a = 8",
 "delete from main.t where a = 2",
 "insert into res select 'q14', (select group_concat(a) from main.u) || '/' || (select group_concat(a) from t)",
]
D = "/dev/shm/shadow%d" % os.getpid(); os.makedirs(D, exist_ok=True)
def run_sqlite(path):
    c = sqlite3.connect(path, isolation_level=None)
    for s in st: c.execute(s)
    c.close()
a, b = D + "/ours.db", D + "/ref.db"
run_sqlite(b)
open(D + "/st", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", a, D + "/st"], capture_output=True, text=True)
fails = [(st[i - 1] if i else "?", l) for i, l in enumerate([l for l in p.stdout.splitlines() if l.startswith("S ")]) if not l.startswith("S 1")]
def dump(path):
    c = sqlite3.connect(path)
    return (c.execute("select * from res order by rowid").fetchall(), c.execute("select type, name, tbl_name, sql from sqlite_master order by name").fetchall(),
            c.execute("select group_concat(a) from t").fetchone(), c.execute("select group_concat(a) from u").fetchone(), c.execute("select group_concat(y) from w").fetchone(),
            c.execute("pragma integrity_check").fetchone())
A, B = dump(a), dump(b)
bad = 0
for name, x, y in zip(("res", "schema", "t", "u", "w", "integrity"), A, B):
    if x != y:
        bad += 1; print("DIFF", name); print("  ours:", x); print("  ref: ", y)
for f in fails: bad += 1; print("FAILED", f)
for f in ("ours.db", "ref.db", "st"):
    if os.path.exists(D + "/" + f): os.unlink(D + "/" + f)
os.rmdir(D)
print("shadow bad", bad)
