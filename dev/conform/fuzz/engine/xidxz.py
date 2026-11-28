# xidxz.py SFR seed [nstmt]: indexes on expressions (CREATE [UNIQUE] INDEX
# ... ON t(expr [COLLATE x] [DESC], ...) [WHERE ...]). sqlite3 writes a file
# with such indexes; a random DML stream (plain / OR REPLACE / OR IGNORE
# inserts, UPDATE, DELETE, late CREATE / DROP INDEX) runs a few statements per
# process on our copy and on a sqlite3 reference. Each statement's ok/error,
# the rows and the schema must match sqlite3, integrity_check must pass on our
# file, and every index b-tree, read straight from the file, must hold for
# each row the WHERE accepts exactly the values sqlite3 computes for its
# expressions (plus the rowid).
import random, subprocess, sqlite3, sys, os, shutil, struct
SFR = sys.argv[1]; seed = int(sys.argv[2]); ns = int(sys.argv[3]) if len(sys.argv) > 3 else 80
R = random.Random(seed)
D = "/dev/shm/xidxz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/o.db"; ref = D + "/r.db"
wal = R.random() < 0.3
c = sqlite3.connect(db)
if wal: c.execute("pragma journal_mode=wal")
c.execute("create table t(a integer primary key, b int, c text, d)")
def val():
    r = R.random()
    if r < 0.12: return None
    if r < 0.55: return R.randrange(-4, 12)
    if r < 0.65: return R.choice([1.5, 4.0, -0.5, 2.25])
    return R.choice(["a", "A", "b", "ab", "Ab", "x", "B", "y", "", "xY", "a "])
def lit(v):
    if v is None: return "null"
    if isinstance(v, str): return "'" + v + "'"
    return repr(v)
EXPRS = ["b + 1", "lower(c)", "length(c)", "abs(b)", "b * 2", "substr(c, 1, 1)", "c || 'x'",
         "coalesce(b, 0)", "typeof(d)", "b % 3", "upper(c)", "-b", "b + d", "c", "(b)", "a % 4",
         "round(d)", "trim(c)", "b > 3", "nullif(b, 2)", "cast(d as text)", "iif(b > 5, 'hi', c)"]
# UNIQUE terms: few distinct values on small tables, enough (40-200) that a
# table filled with INSERT OR IGNORE grows past the 32 rows where conflict
# checks switch to the lookup hashes, while later inserts still collide.
UEXPRS = ["lower(c)", "abs(b)", "b % 3", "substr(c, 1, 1)", "upper(c)", "coalesce(b, 0) + 100 * length(c)",
          "lower(c) || b", "abs(b) || substr(c, 1, 1)", "b * 20 + length(c)", "coalesce(d, b) || lower(c)"]
def term(uniq):
    e = R.choice(UEXPRS if uniq else EXPRS)
    if R.random() < 0.2: e += " collate " + R.choice(["nocase", "rtrim", "binary"])
    if R.random() < 0.25: e += " desc"
    return e
def pred():
    return R.choice(["b > %d" % R.randrange(-2, 8), "c is not null", "b %% 2 = %d" % R.randrange(2),
                     "lower(c) <> 'a'", "a > %d" % R.randrange(20), "length(c) > 1"])
nidx = 0
def mkidx(uniq):
    global nidx
    nidx += 1
    terms = ", ".join(term(uniq) for _ in range(R.choice([1, 1, 2, 3])))
    w = " where " + pred() if R.random() < 0.3 else ""
    return "create %sindex x%d on t(%s)%s" % ("unique " if uniq else "", nidx, terms, w)
nrows = R.choice([8, 30, 150, 400])
early = R.random() < 0.5
def fill():
    # OR IGNORE: rows that would break a UNIQUE index made early are dropped
    c.executemany("insert or ignore into t(b, c, d) values (?, ?, ?)", [(val(), val(), val()) for _ in range(nrows)])
if not early: fill()
made = 0
while made < R.randrange(1, 4):
    try: c.execute(mkidx(R.random() < (0.6 if early else 0.35))); made += 1
    except sqlite3.Error: pass
if early: fill()
c.commit(); c.close()
shutil.copy(db, ref)

def varint(b, i):
    v = 0
    for k in range(9):
        x = b[i + k]
        if k == 8: return (v << 8) | x, i + 9
        v = (v << 7) | (x & 0x7f)
        if x < 0x80: return v, i + k + 1
def record(p):
    hl, i = varint(p, 0); ts = []
    while i < hl: t, i = varint(p, i); ts.append(t)
    out = []; j = hl
    for t in ts:
        if t == 0: out.append(None)
        elif 1 <= t <= 6:
            n = [0, 1, 2, 3, 4, 6, 8][t]; out.append(int.from_bytes(p[j:j + n], "big", signed=True)); j += n
        elif t == 7: out.append(struct.unpack(">d", p[j:j + 8])[0]); j += 8
        elif t in (8, 9): out.append(t - 8)
        else:
            n = (t - 12) // 2 if t >= 12 else 0; s = p[j:j + n]; j += n
            out.append(s.decode() if t % 2 else bytes(s))
    return out
def entries(path, root):
    data = open(path, "rb").read(); ps = int.from_bytes(data[16:18], "big") or 65536
    res = []
    def walk(pn):
        pg = data[(pn - 1) * ps:pn * ps]; h = 100 if pn == 1 else 0
        typ = pg[h]; nc = int.from_bytes(pg[h + 3:h + 5], "big"); hs = 12 if typ == 2 else 8
        for k in range(nc):
            off = int.from_bytes(pg[h + hs + 2 * k:h + hs + 2 * k + 2], "big")
            if typ == 2: walk(int.from_bytes(pg[off:off + 4], "big")); off += 4
            n, q = varint(pg, off)
            assert n <= ps - 35, "overflow payload"
            res.append(record(pg[q:q + n]))
        if typ == 2: walk(int.from_bytes(pg[h + 8:h + 12], "big"))
    walk(root)
    return res
def norm(v):
    if isinstance(v, (int, float)): return (1, float(v))
    if v is None: return (0, 0)
    return (2, repr(v))
def split_terms(s):
    out = []; depth = 0; cur = ""
    for ch in s:
        if ch == "(": depth += 1
        if ch == ")": depth -= 1
        if ch == "," and depth == 0: out.append(cur); cur = ""
        else: cur += ch
    out.append(cur); return out
def check_indexes(path, con):
    bad = 0
    for nm, root, sql in con.execute("select name, rootpage, sql from sqlite_master where type = 'index' and sql is not null").fetchall():
        body = sql[sql.index(" on t(") + 6:]
        w = "1"
        if " where " in body: body, w = body.split(" where ", 1)
        body = body[:body.rindex(")")]
        exprs = []
        for t in split_terms(body):
            t = t.strip()
            for suf in (" desc", " asc"):
                if t.endswith(suf): t = t[:-len(suf)]
            if " collate " in t: t = t[:t.index(" collate ")]
            exprs.append(t)
        want = sorted([tuple(norm(x) for x in r) for r in con.execute("select %s, a from t where %s" % (", ".join(exprs), w))])
        got = sorted([tuple(norm(x) for x in e) for e in entries(path, root)])
        if want != got: bad += 1; print("INDEX", nm, sql, "want", want[:4], "got", got[:4], len(want), len(got))
    return bad

def stmt():
    r = R.random()
    if r < 0.35: return "insert %sinto t(b, c, d) values (%s, %s, %s)" % (R.choice(["", "", "", "or replace ", "or ignore "]), lit(val()), lit(val()), lit(val()))
    if r < 0.65: return "update %st set %s = %s where %s" % (R.choice(["", "or replace ", "or ignore "]), R.choice(["b", "c", "d"]), lit(val()), pred())
    if r < 0.8: return "delete from t where %s" % pred()
    if r < 0.87: return mkidx(R.random() < 0.35)
    if r < 0.9: return "drop index if exists x%d" % R.randrange(1, nidx + 1)
    return "?select a from t where %s order by a" % R.choice(["lower(c) = %s" % lit(val()), "b + 1 = %d" % R.randrange(8), "abs(b) > 3", "c = %s" % lit(val())])
sts = [stmt() for _ in range(ns)]
rc = sqlite3.connect(ref, isolation_level=None)
bad = 0; i = 0
while i < len(sts):
    batch = sts[i:i + R.choice([1, 3, 6])]
    open(D + "/q", "w").write("".join(s + "\0" for s in batch))
    out = subprocess.run([SFR, "z", db, D + "/q"], capture_output=True, text=True, errors="replace")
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
        elif l.startswith("R ") and isinstance(cur, list): cur.append(int(l[2:].lstrip("I")))
    for s, g in zip(batch, got + [None] * len(batch)):
        try:
            r = rc.execute(s.lstrip("?")).fetchall()
            e = [x[0] for x in r] if s.startswith("?") else "ok"
        except sqlite3.Error: e = "err"
        if g != e: bad += 1; print("BAD", s, "sqlite", e, "ours", g)
    i += len(batch)
o = sqlite3.connect(db)
ic = o.execute("pragma integrity_check").fetchall()
if ic != [("ok",)]: bad += 1; print("INTEGRITY", ic[:4])
x = o.execute("select * from t order by a").fetchall(); y = rc.execute("select * from t order by a").fetchall()
if x != y: bad += 1; print("ROWS differ", len(x), len(y))
sx = o.execute("select name, sql from sqlite_master order by name").fetchall(); sy = rc.execute("select name, sql from sqlite_master order by name").fetchall()
if sx != sy: bad += 1; print("SCHEMA", sx, sy)
if wal: o.execute("pragma wal_checkpoint(truncate)")
bad += check_indexes(db, o)
print("seed %d wal %d stmts %d bad %d" % (seed, wal, len(sts), bad))
o.close(); rc.close()
shutil.rmtree(D)
