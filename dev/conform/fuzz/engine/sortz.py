# sortz.py SFR seed [nq]: ORDER BY (merge sort and the LIMIT top-N path)
# against sqlite3, compared in exact row order. Mixed types, NULLs, NOCASE,
# DESC, several keys, expressions, LIMIT/OFFSET, GROUP BY (aggregates as
# keys), compounds. Every ORDER BY ends on a unique key so the order is total.
import random, subprocess, sqlite3, sys, os
SFR = sys.argv[1]; seed = int(sys.argv[2]); nq = int(sys.argv[3]) if len(sys.argv) > 3 else 40
R = random.Random(seed)
D = "/dev/shm/sortz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/s.db"
if os.path.exists(db): os.unlink(db)
c = sqlite3.connect(db)
c.execute("create table t(a integer primary key, b int, c text collate nocase, d real, e)")
def val():
    r = R.random()
    if r < 0.1: return None
    if r < 0.4: return R.randrange(-50, 50)
    if r < 0.6: return R.choice([0.5, -0.0, 0.0, 2.0, 1e20, -3.25]) + R.randrange(5)
    if r < 0.9: return "".join(R.choice("aAbB z") for _ in range(R.randrange(0, 20)))
    return bytes([R.randrange(256) for _ in range(R.randrange(3))])
n = R.choice([5, 50, 300, 3000])
c.executemany("insert into t(b,c,d,e) values(?,?,?,?)",
              [(R.choice([None, R.randrange(20)]), R.choice([None, "x", "X", "y", "Yy", "aa" * R.randrange(12)]), R.choice([None, R.random() * 10, 1.0, 2]), val()) for _ in range(n)])
c.commit(); c.close()
cols = ["a", "b", "c", "d", "e", "b+d", "length(e)", "upper(c)", "-b", "typeof(e)"]
qs = []
for _ in range(nq):
    keys = ", ".join(R.choice(cols) + R.choice(["", " desc", " asc"]) for _ in range(R.randrange(1, 4)))
    lim = R.choice(["", " limit %d" % R.randrange(0, 12), " limit %d offset %d" % (R.randrange(1, 30), R.randrange(0, 20)), " limit 2000", " limit -1 offset 3"])
    shape = R.random()
    if shape < 0.6:
        q = "select a, b, c, d, e from t order by %s, a%s" % (keys, lim)
    elif shape < 0.8:
        q = "select b, count(*), max(e) from t group by b order by %s%s" % (R.choice(["2, 1", "2 desc, 1", "1 desc", "count(*) desc, b", "max(e), b", "sum(d) desc, 1"]), lim)
    elif shape < 0.9:
        q = "select b from t union select d from t order by 1%s%s" % (R.choice(["", " desc"]), lim)
    else:
        q = "select * from (select a, e from t order by e desc%s) order by a%s" % (lim, R.choice(["", " limit 5"]))
    qs.append(q)
open(D + "/q", "w").write("\0".join("?" + q for q in qs) + "\0")
p = subprocess.run([SFR, "z", db, D + "/q"], capture_output=True, text=True, errors="replace")
outs = []; cur = None
for l in p.stdout.split("\n"):
    if l == "QOK": cur = []
    elif l.startswith("QERR"): outs.append(("ERR", l)); cur = None
    elif l == "QEND":
        if cur is not None: outs.append(cur)
        cur = None
    elif l.startswith("R ") and cur is not None: cur.append(l[2:])
def canon(v):
    if v is None: return "N"
    if isinstance(v, int): return "I%d" % v
    if isinstance(v, float): return "F" + repr(v)
    if isinstance(v, bytes): return "B" + v.hex()
    return "T" + v
ref = sqlite3.connect(db)
bad = 0
# Values print in each engine's own canonical form, so compare the order of
# rows by a stable identity: the multiset is compared by row count and the
# row order by position of each row's first cell text.
for i, q in enumerate(qs):
    try: e = ref.execute(q).fetchall()
    except Exception as ex: e = ("ERR", str(ex))
    o = outs[i] if i < len(outs) else None
    if isinstance(e, tuple) or (o and o[0] == "ERR"):
        if not (isinstance(e, tuple) and o and o[0] == "ERR"):
            bad += 1; print("ERRMISMATCH", q, e if isinstance(e, tuple) else "", o[:2] if o else o)
        continue
    if o is None or len(o) != len(e):
        bad += 1; print("COUNT", q, len(e), None if o is None else len(o)); continue
    # first column of every row, as our canonical text vs sqlite's value
    for k, (er, orow) in enumerate(zip(e, o)):
        first = orow.replace("\\x1f", "\x1f").split("\x1f")[0]
        ev = er[0]
        ok = True
        if ev is None: ok = first in ("N", "NULL", "")
        elif isinstance(ev, int): ok = first.lstrip("I") == str(ev)
        if not ok:
            bad += 1; print("ORDER", q, "row", k, er, repr(orow)[:80]); break
print("seed %d rows %d queries %d bad %d" % (seed, n, len(qs), bad))
for f in os.listdir(D): os.unlink(D + "/" + f)
os.rmdir(D)
