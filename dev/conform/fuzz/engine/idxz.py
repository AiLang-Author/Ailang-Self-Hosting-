# idxz.py SFR seed [nq]: index b-tree seeks on tables not decoded yet (lazy
# open). sqlite3 writes a file whose table has columns of every affinity
# (mixed values, NULLs, numeric strings), with BINARY / NOCASE / RTRIM
# collations and indexes that may or may not be usable (ascending, DESC,
# multi-column, a collation other than the column's). Queries with = / IN /
# BETWEEN / < <= > >= on constants of mixed types run a few per process, so
# most find the table cold, and the exact set of rowids must match sqlite3.
import random, subprocess, sqlite3, sys, os, shutil
SFR = sys.argv[1]; seed = int(sys.argv[2]); nq = int(sys.argv[3]) if len(sys.argv) > 3 else 60
R = random.Random(seed)
D = "/dev/shm/idxz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/i.db"
cols = [("ci", "int"), ("ct", "text"), ("cr", "real"), ("cn", "numeric"), ("cb", ""),
        ("cc", "text collate nocase"), ("cx", "text collate rtrim")]
c = sqlite3.connect(db)
c.execute("create table t(a integer primary key, %s)" % ", ".join("%s %s" % x for x in cols))
def val():
    r = R.random()
    if r < 0.08: return None
    if r < 0.35: return R.randrange(-20, 20)
    if r < 0.5: return R.choice([0.5, 2.0, -1.25, 3.0, 1e3]) + R.randrange(3)
    if r < 0.65: return str(R.randrange(-5, 15))
    if r < 0.95: return R.choice(["a", "A", "b", "B ", "b", "ab", "Ab", "x y", "", "z  "]) + R.choice(["", "", " ", "q"])
    return bytes([R.randrange(97, 100) for _ in range(R.randrange(3))])
n = R.choice([20, 300, 3000])
c.executemany("insert into t(%s) values(%s)" % (", ".join(x[0] for x in cols), ", ".join("?" * len(cols))),
              [tuple(val() for _ in cols) for _ in range(n)])
idx = []
for k, (nm, _) in enumerate(cols):
    if R.random() < 0.7:
        kind = R.choice(["", "", "desc", "multi", "nocase", "binary", "unique2"])
        if kind == "desc": c.execute("create index i%d on t(%s desc)" % (k, nm))
        elif kind == "multi": c.execute("create index i%d on t(%s, ci)" % (k, nm))
        elif kind == "nocase": c.execute("create index i%d on t(%s collate nocase)" % (k, nm))
        elif kind == "binary": c.execute("create index i%d on t(%s collate binary)" % (k, nm))
        elif kind == "unique2": c.execute("create unique index i%d on t(%s, a)" % (k, nm))
        else: c.execute("create index i%d on t(%s)" % (k, nm))
c.commit(); c.close()
def lit():
    v = val()
    if v is None: return "null"
    if isinstance(v, bytes): return "x'" + v.hex() + "'"
    if isinstance(v, str): return "'" + v.replace("'", "''") + "'"
    return repr(v)
qs = []
for _ in range(nq):
    nm = R.choice(cols)[0]; r = R.random()
    if r < 0.35: p = "%s = %s" % (nm, lit())
    elif r < 0.5: p = "%s in (%s)" % (nm, ", ".join(lit() for _ in range(R.randrange(1, 4))))
    elif r < 0.65: p = "%s between %s and %s" % (nm, lit(), lit())
    else: p = "%s %s %s" % (nm, R.choice(["<", "<=", ">", ">="]), lit())
    if R.random() < 0.3: p = "%s = %s" % (lit(), nm) if r < 0.35 else p
    if R.random() < 0.2: p += " and %s is not null" % R.choice(cols)[0]
    qs.append("select a from t where %s order by a" % p)
ref = sqlite3.connect(db)
bad = 0; i = 0
while i < len(qs):
    batch = qs[i:i + R.choice([1, 2, 4])]
    open(D + "/q", "w").write("\0".join("?" + q for q in batch) + "\0")
    out = subprocess.run([SFR, "z", db, D + "/q"], capture_output=True, text=True, errors="replace").stdout
    res = []; cur = None
    for l in out.split("\n"):
        if l == "QOK": cur = []
        elif l.startswith("QERR"): res.append(("ERR", l)); cur = "skip"
        elif l == "QEND":
            if cur != "skip": res.append(cur)
            cur = None
        elif l.startswith("R ") and isinstance(cur, list): cur.append(int(l[2:].lstrip("I")))
    for q, o in zip(batch, res + [None] * len(batch)):
        try: e = [x[0] for x in ref.execute(q).fetchall()]
        except Exception as ex: e = ("ERR", str(ex))
        if o != e and not (isinstance(o, tuple) and isinstance(e, tuple)):
            bad += 1; print("BAD", q, "sqlite", e if isinstance(e, tuple) else e[:8], "ours", o if not isinstance(o, list) else o[:8])
    i += len(batch)
print("seed %d rows %d queries %d bad %d" % (seed, n, len(qs), bad))
shutil.rmtree(D)
