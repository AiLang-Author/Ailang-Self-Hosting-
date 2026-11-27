# Differential test of WHERE lookups (=, IN, <, <=, >, >=, BETWEEN) on
# columns of every affinity and collation, interleaved with writes so the
# sorted copies go stale and pending. Query results are captured into a
# table (ordered by rowid) and compared with sqlite3's.
# usage: rngz.py SFR seed [N]   (REF_SFR=other-build compares two builds)
import random, subprocess, sqlite3, sys, os
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 300
R = random.Random(seed)
COLS = [("a", "integer"), ("b", "real"), ("c", "text"), ("d", ""), ("e", "numeric"), ("f", "text collate nocase"), ("g", "text collate rtrim"), ("h", "blob")]
def val():
    k = R.random()
    if k < 0.08: return "null"
    if k < 0.35: return str(R.randint(-50, 50))
    if k < 0.5: return repr(round(R.uniform(-50, 50), R.choice([0, 1, 2])))
    if k < 0.8: return "'%s'" % R.choice(["a", "A", "b", "B ", "abc", "Abc", "10", "9", "010", " 5", "5", "-3", "2.5", "x y", "", "zz", "1e1", "Z"])
    if k < 0.9: return str(R.randint(-10**15, 10**15))
    return "x'%s'" % R.choice(["", "00", "61", "ff", "3130"])
def probe():
    k = R.random()
    if k < 0.75: return val()
    if k < 0.85: return "cast(%s as %s)" % (val(), R.choice(["integer", "text", "real", "numeric", "blob"]))
    if k < 0.92: return "(%s + 0)" % R.choice([str(R.randint(-20, 20)), "'7'"])
    return "(select %s)" % val()
def pred():
    col = R.choice([c for c, _ in COLS] + ["rowid", "id"])
    k = R.random()
    if k < 0.2: return "%s = %s" % (col, probe())
    if k < 0.55:
        op = R.choice(["<", "<=", ">", ">="])
        return "%s %s %s" % (col, op, probe()) if R.random() < 0.7 else "%s %s %s" % (probe(), op, col)
    if k < 0.75: return "%s %sbetween %s and %s" % (col, R.choice(["", "", "", "not "]), probe(), probe())
    if k < 0.9: return "%s %sin (%s)" % (col, R.choice(["", "", "", "not "]), ", ".join(probe() for _ in range(R.randint(0, 4))))
    return "%s like '%s'" % (col, R.choice(["a%", "%b", "1%"]))
def where():
    w = pred()
    for _ in range(R.choice([0, 0, 1, 1, 2])): w += R.choice([" and ", " and ", " or "]) + pred()
    return w
cols = ", ".join("%s %s" % c for c in COLS)
st = ["create table t(id integer primary key, %s)" % cols, "create table res(q int, v)"]
def ins(n):
    for _ in range(n):
        st.append("insert into t(%s) values (%s)" % (", ".join(c for c, _ in COLS), ", ".join(val() for _ in COLS)))
ins(R.randint(20, 120))
q = 0
for _ in range(N):
    k = R.random()
    if k < 0.6:
        st.append("insert into res select %d, group_concat(id, ',') from (select id from t where %s order by id)" % (q, where())); q += 1
    elif k < 0.75: ins(R.randint(1, 8))
    elif k < 0.87: st.append("update t set %s = %s where %s" % (R.choice([c for c, _ in COLS]), val(), where()))
    elif k < 0.95: st.append("delete from t where %s" % where())
    else: st.append("insert into res select %d, count(*) from t where %s" % (q, where())); q += 1
D = "/dev/shm/rngz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
a, b = D + "/ours.db", D + "/ref.db"
open(D + "/st", "w").write("\0".join(st) + "\0")
REF = os.environ.get("REF_SFR")   # compare against another build instead of sqlite3
if REF:
    pr = subprocess.run([REF, "z", b, D + "/st"], capture_output=True, text=True, timeout=600)
    errs = [None if l.startswith("S 1") else l for l in pr.stdout.splitlines() if l.startswith("S ")]
else:
    c = sqlite3.connect(b, isolation_level=None); errs = []
    for s in st:
        try: c.execute(s); errs.append(None)
        except sqlite3.Error as e: errs.append(str(e))
    c.close()
p = subprocess.run([SFR, "z", a, D + "/st"], capture_output=True, text=True, timeout=600)
oks = [l for l in p.stdout.splitlines() if l.startswith("S ")]
bad = 0
for i, s in enumerate(st):
    ok = i < len(oks) and oks[i].startswith("S 1")
    if ok != (errs[i] is None):
        bad += 1
        if bad <= 10: print("STATUS", s[:200], "| ours:", oks[i] if i < len(oks) else "?", "| sqlite:", errs[i])
A = sqlite3.connect(a); B = sqlite3.connect(b)
ra = dict(A.execute("select q, v from res").fetchall()); rb = dict(B.execute("select q, v from res").fetchall())
qs = [s for s in st if s.startswith("insert into res")]
for qi in sorted(set(ra) | set(rb)):
    if ra.get(qi) != rb.get(qi):
        bad += 1
        if bad <= 20: print("DIFF", qs[qi][:220], "| ours:", str(ra.get(qi))[:80], "| sqlite:", str(rb.get(qi))[:80])
ta = A.execute("select * from t order by id").fetchall(); tb = B.execute("select * from t order by id").fetchall()
if ta != tb: bad += 1; print("TABLE DIFF", len(ta), len(tb))
ic = A.execute("pragma integrity_check").fetchone()[0]
if ic != "ok": bad += 1; print("INTEGRITY", ic)
for f in ("ours.db", "ref.db", "st"):
    if os.path.exists(D + "/" + f): os.unlink(D + "/" + f)
os.rmdir(D)
print("SEED", seed, "stmts", len(st), "queries", q, "bad", bad)
