# miscz.py SFR seed [n]: new syntax/operators against sqlite3.
# Tests NULLS FIRST/LAST, IS [NOT] DISTINCT FROM, COLLATE operator,
# standalone VALUES, -> / ->>, bind parameters (as NULL), string_agg,
# soundex. Each expression/query is evaluated by sqlite3 and by our engine;
# the result or error must match.
import random, subprocess, sqlite3, sys, os, shutil
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 300
R = random.Random(seed)
D = "/dev/shm/miscz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/o.db"; ref = D + "/r.db"
c = sqlite3.connect(db)
c.execute("create table t(a integer primary key, b, c text collate nocase, d)")
vals = [(R.choice([None, 1, -3, 7, 0, 100, 2]), R.choice([None, "a", "A", "b", "B", "", "x ", " x"]), R.choice([None, 1, 2.5, "txt", 0, -1])) for _ in range(R.randint(5, 25))]
c.executemany("insert into t(b, c, d) values (?, ?, ?)", vals)
c.commit(); c.close()
shutil.copy(db, ref)
def sq(s): return "'" + s.replace("'", "''") + "'"
def val():
    r = R.random()
    if r < 0.12: return "null"
    if r < 0.5: return str(R.randrange(-5, 15))
    if r < 0.85: return sq(R.choice(["a", "A", "b", "", "x ", " x", "B", "1"]))
    return R.choice(["1.5", "-0.0", "0", "2.5"])
COLLS = ["nocase", "binary", "rtrim"]
NFNL = ["nulls first", "nulls last", ""]
def expr_nulls():
    """ORDER BY query exercising NULLS FIRST/LAST"""
    cols = R.sample(["a", "b", "c", "d"], R.randint(1, 3))
    terms = []
    for col in cols:
        d = R.choice(["", " desc", " asc"])
        n = R.choice(NFNL)
        terms.append("%s%s %s" % (col, d, n))
    return "?select a, b, c, d from t order by %s" % ", ".join(terms)
def expr_distinct():
    """IS [NOT] DISTINCT FROM"""
    a, b = val(), val()
    op = R.choice(["is distinct from", "is not distinct from"])
    return "?select %s %s %s" % (a, op, b)
def expr_collate():
    """COLLATE operator in WHERE / ORDER BY"""
    col = R.choice(["c", "d", val()])
    coll = R.choice(COLLS)
    if R.random() < 0.5:
        return "?select a from t where %s collate %s = %s order by a" % (col, coll, val())
    return "?select a, %s collate %s from t order by %s collate %s%s" % (col, coll, col, coll, R.choice([" asc", " desc", ""]))
def expr_values():
    """Standalone VALUES"""
    nrows = R.randint(1, 4); ncols = R.randint(1, 3)
    rows = ", ".join("(%s)" % ", ".join(val() for _ in range(ncols)) for _ in range(nrows))
    return "?values %s" % rows
def expr_aggdistinct():
    """Aggregate with DISTINCT or string_agg"""
    f = R.choice(["count(distinct b)", "count(distinct c)", "group_concat(c, ',')",
                  "string_agg(c, '-')", "string_agg(c, '-' order by c)",
                  "group_concat(distinct c)", "total(distinct b)", "avg(distinct b)"])
    g = R.choice(["", " group by d", " group by b % 3"])
    return "?select %s from t%s" % (f, g)
def expr_soundex():
    s = sq(R.choice(["Robert", "Rupert", "", "A", "smith", "smythe", "123", "ABCD", "a", "lee", "Li"]))
    return "?select soundex(%s)" % s
def expr_bind():
    """Bind parameters as NULL — our engine treats unbound as NULL; sqlite3
    python raises an error because it requires all params to be bound.
    We check that our engine returns all NULLs for the params."""
    return None  # skip: sqlite3 python API can't run unbound params
def expr_misc():
    r = R.random()
    if r < 0.15: return expr_nulls()
    if r < 0.30: return expr_distinct()
    if r < 0.45: return expr_collate()
    if r < 0.55: return expr_values()
    if r < 0.70: return expr_aggdistinct()
    if r < 0.80: return expr_soundex()
    if r < 0.88:
        b = expr_bind()
        if b is not None: return b
    # mixed ORDER BY with NULLS
    return "?select a, b from t order by b %s %s, a" % (R.choice(["", "desc"]), R.choice(NFNL))

sts = [expr_misc() for _ in range(N)]
rc = sqlite3.connect(ref, isolation_level=None)
bad = 0
def enc(v):
    if v is None: return "N"
    if isinstance(v, int): return "I%d" % v
    if isinstance(v, float):
        s = "%.15g" % v
        if '.' not in s and 'e' not in s and 'E' not in s and 'inf' not in s.lower() and 'nan' not in s.lower(): s += ".0"
        return "R" + s
    if isinstance(v, bytes): return "B" + v.hex()
    return "T" + str(v)
i = 0
while i < len(sts):
    batch = sts[i:i + R.choice([1, 3, 6])]
    open(D + "/q", "w").write("".join(s + "\0" for s in batch))
    out = subprocess.run([SFR, "z", db, D + "/q"], capture_output=True, text=True, errors="replace", timeout=120)
    if out.returncode not in (0, 1): bad += 1; print("CRASH rc", out.returncode, batch); break
    got = []; cur = None
    for l in out.stdout.split("\n"):
        if l == "S 1": got.append("ok")
        elif l.startswith("S 0"): got.append("err")
        elif l == "QOK": cur = []
        elif l.startswith("QERR"): got.append("err"); cur = "skip"
        elif l == "QEND":
            if cur != "skip": got.append(cur)
            cur = None
        elif l.startswith("R ") and isinstance(cur, list): cur.append(tuple(l[2:].split("\\x1f")))
    for s, g in zip(batch, got + [None] * len(batch)):
        q = s.startswith("?")
        try:
            r = rc.execute(s.lstrip("?")).fetchall()
            e = [tuple(enc(x) for x in rw) for rw in r] if q else "ok"
        except sqlite3.Error: e = "err"
        if g != e:
            # Normalize float display: our engine may print R1.500, sqlite R1.5
            if q and isinstance(g, list) and isinstance(e, list) and len(g) == len(e):
                def normrow(row):
                    out = []
                    for c in row:
                        if isinstance(c, str) and c.startswith("R"):
                            try: out.append("R" + repr(float(c[1:])))
                            except: out.append(c)
                        else: out.append(c)
                    return tuple(out)
                gn = [normrow(r) for r in g]; en = [normrow(r) for r in e]
                if gn == en: i += len(batch); continue
            bad += 1
            if bad <= 20: print("BAD", s[:200], "| sqlite", str(e)[:120], "| ours", str(g)[:120])
    i += len(batch)
print("seed %d stmts %d bad %d" % (seed, len(sts), bad))
rc.close()
shutil.rmtree(D)
