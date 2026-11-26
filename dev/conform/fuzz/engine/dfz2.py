# Tree-shape stress for the in-place commit: wide keys make deep trees fast;
# phases grow, churn, and empty the trees with small autocommit statements.
import random, subprocess, sqlite3, sys, os
SFR = sys.argv[1]; seed = int(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
R = random.Random(seed)
D = "/dev/shm/dfy%d" % os.getpid(); os.makedirs(D, exist_ok=True)
ours = D + "/o.db"; ref = D + "/r.db"
for f in (ours, ref):
    for suf in ("", "-journal"):
        try: os.unlink(f + suf)
        except FileNotFoundError: pass
def key():
    w = R.choice([30, 120, 400, 900, 2500])
    return "".join(R.choice("abcdefgh") for _ in range(w))
st = ["create table t(a integer primary key, b int, c text)",
      "create index tc on t(c)", "create index tbc on t(b desc, c)", "create index tb on t(b)"]
ids = []
for i in range(n):  # grow
    a = R.randint(1, 10**6)
    st.append("insert or ignore into t values (%d, %d, '%s')" % (a, R.randint(0, 99), key())); ids.append(a)
for i in range(n // 2):  # churn
    q = R.random(); a = R.choice(ids)
    if q < 0.3: st.append("update t set c = '%s' where a = %d" % (key(), a))
    elif q < 0.5: st.append("update t set b = b + 1 where a = %d" % a)
    elif q < 0.6: st.append("update t set a = %d where a = %d" % (R.randint(1, 10**6), a))
    elif q < 0.8: st.append("delete from t where a = %d" % a)
    else:
        a2 = R.randint(1, 10**6); st.append("insert or replace into t values (%d, %d, '%s')" % (a2, R.randint(0, 99), key())); ids.append(a2)
R.shuffle(ids)
for a in ids[: int(len(ids) * 0.97)]:  # empty most of it
    st.append("delete from t where a = %d" % a)
st.append("delete from t where b %% 2 = 0")
c = sqlite3.connect(ref, isolation_level=None)
for s in st:
    try: c.execute(s)
    except sqlite3.Error: pass
c.close()
open(D + "/st", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", ours, D + "/st"], capture_output=True, text=True, timeout=3000)
bad = []
if p.returncode != 0: bad.append("CRASH %d %s" % (p.returncode, p.stdout[-200:]))
o = sqlite3.connect(ours); r = sqlite3.connect(ref)
ic = o.execute("pragma integrity_check").fetchall()
if ic != [("ok",)]: bad.append("integrity " + repr(ic[:4]))
for q in ["select * from t order by a", "select a from t indexed by tc order by c, a",
          "select a from t indexed by tbc order by b desc, c, a", "select a from t indexed by tb order by b, a"]:
    if o.execute(q).fetchall() != r.execute(q).fetchall(): bad.append("differs " + q)
pc = o.execute("pragma page_count").fetchone()[0]; fl = o.execute("pragma freelist_count").fetchone()[0]
print("SEED", seed, "BAD" if bad else "ok", p.stderr.strip(), "pages", pc, "free", fl, "rows", o.execute("select count(*) from t").fetchone()[0], "|", "; ".join(bad))
