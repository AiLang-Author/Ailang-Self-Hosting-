# pidxz.py SFR seed [nstmt]: partial indexes (CREATE [UNIQUE] INDEX ... WHERE).
# sqlite3 writes a file whose table has partial indexes, plain and UNIQUE,
# with predicates over the indexed column, another column, or a function. A
# random stream of INSERT / UPDATE / DELETE / INSERT OR REPLACE / OR IGNORE
# and a late CREATE [UNIQUE] INDEX ... WHERE runs, a few statements per
# process (so both the delta commit and the lazy open/seek paths run), on our
# copy and on a sqlite3 reference. Each statement's ok/error must match, the
# rows must match, sqlite3's integrity_check must pass on our file (it checks
# that every index holds exactly the rows its WHERE accepts), and queries that
# could be answered by a partial index must return sqlite3's rows.
import random, subprocess, sqlite3, sys, os, shutil
SFR = sys.argv[1]; seed = int(sys.argv[2]); ns = int(sys.argv[3]) if len(sys.argv) > 3 else 80
R = random.Random(seed)
D = "/dev/shm/pidxz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/o.db"; ref = D + "/r.db"
wal = R.random() < 0.3
c = sqlite3.connect(db)
if wal: c.execute("pragma journal_mode=wal")
c.execute("create table t(a integer primary key, b int, c text, d)")
def val():
    r = R.random()
    if r < 0.15: return None
    if r < 0.6: return R.randrange(-3, 12)
    if r < 0.7: return R.choice([1.5, 4.0, -0.5])
    return R.choice(["a", "A", "b", "ab", "x", "B", "y", ""])
def lit(v):
    if v is None: return "null"
    if isinstance(v, str): return "'" + v + "'"
    return repr(v)
def pred():
    return R.choice(["b > %d" % R.randrange(-2, 8), "b is not null", "c is not null",
                     "b %% 2 = %d" % R.randrange(2), "c like 'a%'", "d > %d" % R.randrange(5),
                     "b between %d and %d" % (R.randrange(-2, 4), R.randrange(3, 10)),
                     "lower(c) <> 'a'", "c = 'b' or b < 3", "a > %d" % R.randrange(20)])
def upred():
    # selective, so a UNIQUE partial index can exist and still see conflicts
    return R.choice(["b = %d" % R.randrange(-2, 10), "c = %s" % lit(val()), "d = %d" % R.randrange(4),
                     "b > %d" % R.randrange(6, 11), "a > %d" % R.randrange(8, 40), "c like 'a%' and b > 4"])
nrows = R.choice([8, 30, 120])
c.executemany("insert into t(b, c, d) values (?, ?, ?)", [(val(), val(), val()) for _ in range(nrows)])
nidx = 0
def mkidx(uniq):
    global nidx
    nidx += 1
    col = R.choice(["b", "c", "d", "b, c", "c collate nocase", "b desc"])
    return "create %sindex p%d on t(%s) where %s" % ("unique " if uniq else "", nidx, col, upred() if uniq else pred())

# Index entries straight from the file's b-tree: sqlite3's integrity_check
# does not notice an entry for a row a partial index's WHERE rejects.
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
        elif t == 7:
            import struct; out.append(struct.unpack(">d", p[j:j + 8])[0]); j += 8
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
def check_indexes(path, con):
    bad = 0
    for nm, root, sql in con.execute("select name, rootpage, sql from sqlite_master where type = 'index' and sql is not null"):
        w = sql.split(" where ", 1)[1] if " where " in sql else "1"
        want = sorted(r[0] for r in con.execute("select a from t where " + w))
        got = sorted(e[-1] for e in entries(path, root))
        if want != got: bad += 1; print("INDEX", nm, sql, "want", want[:10], "got", got[:10])
    return bad
made = 0
while made < R.randrange(1, 4):
    s = mkidx(R.random() < 0.5)
    try: c.execute(s); made += 1
    except sqlite3.Error: pass
c.commit(); c.close()
shutil.copy(db, ref)
def stmt():
    r = R.random()
    if r < 0.35: return "insert %sinto t(b, c, d) values (%s, %s, %s)" % (R.choice(["", "", "", "or replace ", "or ignore "]), lit(val()), lit(val()), lit(val()))
    if r < 0.65: return "update %st set %s = %s where %s" % (R.choice(["", "or replace ", "or ignore "]), R.choice(["b", "c", "d"]), lit(val()), pred())
    if r < 0.8: return "delete from t where %s" % pred()
    if r < 0.86: return mkidx(R.random() < 0.5)
    if r < 0.9: return "drop index if exists p%d" % R.randrange(1, nidx + 1)
    return "?select a from t where %s order by a" % R.choice(["b > %d" % R.randrange(8), "b = %d" % R.randrange(8), "c = %s" % lit(val()), "c is not null and b > 2"])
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
o.execute("pragma wal_checkpoint(truncate)") if wal else None
bad += check_indexes(db, o)
print("seed %d wal %d stmts %d bad %d" % (seed, wal, len(sts), bad))
o.close(); rc.close()
shutil.rmtree(D)
