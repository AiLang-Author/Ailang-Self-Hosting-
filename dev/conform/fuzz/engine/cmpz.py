# Single-predicate comparison semantics on mixed-type columns of every
# affinity/collation, against sqlite3. One fixed table; each predicate's
# matching ids are captured and compared.
# usage: cmpz.py SFR seed [N]
import random, subprocess, sqlite3, sys, os
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 400
R = random.Random(seed)
COLS = [("a", "integer"), ("b", "real"), ("c", "text"), ("d", ""), ("e", "numeric"), ("f", "text collate nocase"), ("g", "text collate rtrim"), ("h", "blob")]
VALS = ["null", "0", "5", "-3", "10", "9", "2.5", "-0.5", "1e1", "100000000000000", "'a'", "'A'", "'b'", "'B '", "'abc'", "'10'", "'9'", "'010'", "' 5'", "'5'", "'-3'", "'2.5'", "'1e1'", "''", "'x y'", "x''", "x'00'", "x'61'", "x'3130'", "'5 '", "'0x10'"]
def probe():
    k = R.random()
    if k < 0.7: return R.choice(VALS)
    if k < 0.85: return "cast(%s as %s)" % (R.choice(VALS), R.choice(["integer", "text", "real", "numeric", "blob"]))
    if k < 0.93: return "(%s + 0)" % R.choice(VALS)
    return R.choice(["(select %s)" % R.choice(VALS), "(%s || '')" % R.choice(VALS), "-%s" % R.choice(VALS[1:10])])
def pred():
    col = R.choice([c for c, _ in COLS] + ["id"])
    k = R.random()
    if k < 0.25: op = R.choice(["=", "==", "<>", "!=", "is", "is not"])
    elif k < 0.6: op = R.choice(["<", "<=", ">", ">="])
    elif k < 0.75: return "%s %sbetween %s and %s" % (col, R.choice(["", "not "]), probe(), probe())
    elif k < 0.9: return "%s %sin (%s)" % (col, R.choice(["", "not "]), ", ".join(probe() for _ in range(R.randint(0, 3))))
    else: return "%s %s %s" % (col, R.choice(["like", "glob", "not like"]), R.choice(["'a%'", "'A%'", "'%b'", "'1%'", "'5'", "'_'", "'*'", "'[a-b]*'"]))
    return "%s %s %s" % (col, op, probe()) if R.random() < 0.7 else "%s %s %s" % (probe(), op, col)
st = ["create table t(id integer primary key, %s)" % ", ".join("%s %s" % c for c in COLS), "create table res(q int, v)"]
for i, v in enumerate(VALS):
    st.append("insert into t(%s) values (%s)" % (", ".join(c for c, _ in COLS), ", ".join([v] * len(COLS))))
for i in range(40):
    st.append("insert into t(%s) values (%s)" % (", ".join(c for c, _ in COLS), ", ".join(R.choice(VALS) for _ in COLS)))
preds = [pred() for _ in range(N)]
for qi, p in enumerate(preds):
    st.append("insert into res select %d, group_concat(id, ',') from (select id from t where %s order by id)" % (qi, p))
D = "/dev/shm/cmpz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
a, b = D + "/ours.db", D + "/ref.db"
c = sqlite3.connect(b, isolation_level=None); errs = []
for s in st:
    try: c.execute(s); errs.append(None)
    except sqlite3.Error as e: errs.append(str(e))
c.close()
open(D + "/st", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", a, D + "/st"], capture_output=True, text=True, timeout=600)
oks = [l for l in p.stdout.splitlines() if l.startswith("S ")]
bad = 0
for i, s in enumerate(st):
    ok = i < len(oks) and oks[i].startswith("S 1")
    if ok != (errs[i] is None):
        bad += 1; print("STATUS", s[:160], "| ours:", oks[i] if i < len(oks) else "?", "| sqlite:", errs[i])
A = dict(sqlite3.connect(a).execute("select q, v from res").fetchall()); B = dict(sqlite3.connect(b).execute("select q, v from res").fetchall())
ta = sqlite3.connect(a).execute("select * from t order by id").fetchall(); tb = sqlite3.connect(b).execute("select * from t order by id").fetchall()
if ta != tb: bad += 1; print("TABLE DIFF")
for qi, pr in enumerate(preds):
    if A.get(qi) != B.get(qi):
        bad += 1
        if bad <= 40: print("DIFF", pr, "| ours:", A.get(qi), "| sqlite:", B.get(qi))
for f in ("ours.db", "ref.db", "st"):
    if os.path.exists(D + "/" + f): os.unlink(D + "/" + f)
os.rmdir(D)
print("SEED", seed, "preds", N, "bad", bad)
