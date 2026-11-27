# lazyz.py SFR seed [nops]: lazy open. sqlite3 writes a file with several
# tables (one with a generated column); our engine opens it and runs queries,
# writes, INSERT ... SELECT across tables, DROP, CREATE INDEX and
# rolled-back transactions, touching tables in random order so some are still
# undecoded when a write or schema change comes. (ALTER TABLE is not
# supported by the engine yet.) The same statements run in
# sqlite3 on a copy; query results, statement outcomes and final contents
# must match, and sqlite3's integrity_check must pass on our file.
import random, subprocess, sqlite3, sys, os, shutil
SFR = sys.argv[1]; seed = int(sys.argv[2]); nops = int(sys.argv[3]) if len(sys.argv) > 3 else 60
R = random.Random(seed)
D = "/dev/shm/lazyz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
ours = D + "/o.db"; ref = D + "/r.db"
for f in (ours, ref):
    for suf in ("", "-journal", "-wal", "-shm"):
        try: os.unlink(f + suf)
        except FileNotFoundError: pass
c = sqlite3.connect(ours)
NT = R.randrange(2, 6)
for t in range(NT):
    c.execute("create table t%d(a integer primary key, b int, c text)" % t)
    c.executemany("insert into t%d(b,c) values(?,?)" % t, [(R.randrange(100), "s%d" % R.randrange(1000)) for _ in range(R.choice([0, 3, 50, 800]))])
    if R.random() < 0.4: c.execute("create index t%di on t%d(b)" % (t, t))
c.execute("create table g(x int, y int generated always as (x*2) virtual)")
c.executemany("insert into g(x) values(?)", [(i,) for i in range(20)])
c.commit(); c.close()
shutil.copy(ours, ref)
alive = list(range(NT)); cols = {t: ["a", "b", "c"] for t in range(NT)}
st = []; intx = False
for _ in range(nops):
    if not alive: break
    t = R.choice(alive); r = R.random()
    if r < 0.45:
        col = R.choice(cols[t])
        st.append("?" + R.choice(["select count(*), sum(b) from t%d" % t, "select %s from t%d where a = %d" % (col, t, R.randrange(1, 60)),
                                   "select * from t%d where b between %d and %d order by a" % (t, R.randrange(50), R.randrange(50, 100)),
                                   "select count(*) from t%d x join t%d y on x.b = y.b" % (t, R.choice(alive)), "select y, x from g order by x desc limit 3"]))
    elif r < 0.6: st.append("insert into t%d(b,c) values(%d,'n%d')" % (t, R.randrange(100), R.randrange(99)))
    elif r < 0.68: st.append("update t%d set b = b + 1 where a %% 7 = %d" % (t, R.randrange(7)))
    elif r < 0.74: st.append("delete from t%d where b < %d" % (t, R.randrange(20)))
    elif r < 0.8: st.append("insert into t%d(b,c) select b+1, c from t%d where a < %d" % (t, R.choice(alive), R.randrange(1, 20)))
    elif r < 0.84: st.append("create index if not exists t%dx on t%d(c)" % (t, t))
    elif r < 0.87 and len(alive) > 1: st.append("drop table t%d" % t); alive.remove(t)
    elif r < 0.93 and not intx: st.append("begin"); intx = True
    elif intx: st.append(R.choice(["commit", "rollback"])); intx = False
if intx: st.append("commit")
for t in alive: st.append("?select * from t%d order by a" % t)
st.append("?select * from g order by x")
open(D + "/s", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", ours, D + "/s"], capture_output=True, text=True, errors="replace")
lines = [l for l in p.stdout.split("\n") if l]
# our outcomes: "S 1"/"S 0 msg" per statement, QOK..QEND/QERR per query
outs = []; i = 0
while i < len(lines):
    l = lines[i]
    if l.startswith("S "): outs.append(("S", l[2] == "1")); i += 1
    elif l == "QOK":
        rows = []; i += 1
        while i < len(lines) and lines[i] != "QEND": rows.append(lines[i][2:]); i += 1
        outs.append(("Q", len(rows))); i += 1
    elif l.startswith("QERR"): outs.append(("QE", l)); i += 2
    else: i += 1
rc = sqlite3.connect(ref, isolation_level=None)
bad = 0
for k, s in enumerate(st):
    o = outs[k] if k < len(outs) else None
    if s.startswith("?"):
        try: e = ("Q", len(rc.execute(s[1:]).fetchall()))
        except Exception as ex: e = ("QE", str(ex))
        if o is None or o[0] != e[0] or (e[0] == "Q" and o[1] != e[1]):
            bad += 1; print("QUERY", s, e, o)
    else:
        try: rc.execute(s); ok = True
        except Exception: ok = False
        if o is None or o != ("S", ok):
            bad += 1; print("STMT", s, ok, o)
rc.close()
# final contents through sqlite3 on both files
a = sqlite3.connect(ours); b = sqlite3.connect(ref)
ic = a.execute("pragma integrity_check").fetchone()[0]
if ic != "ok": bad += 1; print("INTEGRITY", ic)
for t in alive + ["g"]:
    nm = "t%d" % t if t != "g" else "g"
    x = a.execute("select * from %s order by 1" % nm).fetchall(); y = b.execute("select * from %s order by 1" % nm).fetchall()
    if x != y: bad += 1; print("CONTENT", nm, len(x), len(y))
print("seed %d tables %d stmts %d bad %d" % (seed, NT, len(st), bad))
shutil.rmtree(D)
