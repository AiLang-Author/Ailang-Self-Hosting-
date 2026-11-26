# Differential test of the in-place commit path: random DML on indexed
# tables, run by sfr.x (our engine, file-backed) and by sqlite3; compare the
# statement outcomes, sqlite3's integrity_check of our file, and contents.
import random, subprocess, sqlite3, sys, os
SFR = sys.argv[1]; seed = int(sys.argv[2]); nops = int(sys.argv[3]) if len(sys.argv) > 3 else 400
R = random.Random(seed)
D = "/dev/shm/dfz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
ours = D + "/o.db"; ref = D + "/r.db"
for f in (ours, ref):
    for suf in ("", "-journal", "-wal", "-shm"):
        try: os.unlink(f + suf)
        except FileNotFoundError: pass
schema = [
    "create table t(a integer primary key, b int, c text, d text)",
    "create index tb on t(b)",
    "create index tcb on t(c, b desc)",
    "create unique index td on t(d collate nocase)" if R.random() < 0.5 else "create index td on t(d)",
    "create table u(k text primary key, v int, w blob)",
    "create index uv on u(v desc, k)",
    "create table s(x int unique, y real)",
]
def txt(big):
    n = R.choice([0, 1, 5, 20, 60]) if not big else R.choice([500, 1500, 3000, 4500, 9000])
    return "".join(R.choice("abcXYZ ") for _ in range(n))
def lit(v):
    if v is None: return "null"
    if isinstance(v, str): return "'" + v.replace("'", "''") + "'"
    return repr(v)
def val():
    r = R.random()
    if r < 0.1: return None
    if r < 0.5: return R.randint(-50, 300)
    if r < 0.6: return R.randint(-50, 300) + 0.5
    return txt(R.random() < 0.15)
ops = []
intx = False
for i in range(nops):
    r = R.random()
    if r < 0.05 and not intx: ops.append("begin"); intx = True; continue
    if r < 0.10 and intx: ops.append(R.choice(["commit", "commit", "rollback"])); intx = False; continue
    tb = R.random()
    if tb < 0.6:
        q = R.random()
        if q < 0.45:
            a = R.choice(["null", str(R.randint(1, 400))])
            ops.append("insert %sinto t values (%s, %s, %s, %s)" % (R.choice(["", "or replace ", "or ignore "]), a, lit(val()), lit(val()), lit(val())))
        elif q < 0.7:
            ops.append("update t set %s = %s where a %% %d = %d" % (R.choice("bcd"), lit(val()), R.randint(3, 40), R.randint(0, 2)))
        elif q < 0.8:
            ops.append("update t set a = a + %d where a between %d and %d" % (R.choice([-3, 1000, 7]), R.randint(0, 400), R.randint(0, 400)))
        elif q < 0.95:
            ops.append("delete from t where a %% %d = %d" % (R.randint(2, 30), R.randint(0, 3)))
        else:
            ops.append("delete from t where b > %d" % R.randint(0, 300))
    elif tb < 0.85:
        q = R.random()
        k = lit(R.choice(["k%d" % R.randint(0, 200), txt(R.random() < 0.2)]))
        if q < 0.6: ops.append("insert or replace into u values (%s, %s, x'%s')" % (k, lit(R.randint(0, 50)), os.urandom(R.choice([0, 4, 900, 5000])).hex()))
        elif q < 0.8: ops.append("update u set v = v + 1 where v %% %d = 0" % R.randint(2, 9))
        else: ops.append("delete from u where v %% %d = 1" % R.randint(2, 9))
    else:
        q = R.random()
        if q < 0.7: ops.append("insert into s values (%s, %s)" % (R.randint(0, 100), R.randint(0, 4000) / 8))
        else: ops.append("delete from s where x %% %d = 0" % R.randint(2, 7))
if intx: ops.append("commit")
stmts = schema + ops
# reference
c = sqlite3.connect(ref, isolation_level=None)
want = []
for st in stmts:
    try: c.execute(st); want.append(1)
    except sqlite3.Error as e: want.append(0)
c.close()
# ours: split in two processes so the second starts from a loaded file
cut = len(schema) + len(ops) // 2
# a transaction must not span the cut
depth = 0
for i, st in enumerate(stmts):
    if st == "begin": depth = 1
    elif st in ("commit", "rollback"): depth = 0
    if i >= cut and depth == 0: cut = i + 1; break
got = []; stat = []
for part in (stmts[:cut], stmts[cut:]):
    if not part: continue
    open(D + "/st", "w").write("\0".join(part) + "\0")
    p = subprocess.run([SFR, "z", ours, D + "/st"], capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        print("SEED", seed, "CRASH rc", p.returncode, p.stdout[-300:], p.stderr[-300:]); sys.exit(1)
    for line in p.stdout.splitlines():
        if line.startswith("S "): got.append(int(line.split()[1]))
    stat.append(p.stderr.strip())
bad = []
if got != want:
    for i, (a, b) in enumerate(zip(got, want)):
        if a != b: bad.append("stmt %d ours %d sqlite %d: %s" % (i, a, b, stmts[i][:120])); break
    if len(got) != len(want): bad.append("count %d vs %d" % (len(got), len(want)))
o = sqlite3.connect(ours); r = sqlite3.connect(ref)
ic = o.execute("pragma integrity_check").fetchall()
if ic != [("ok",)]: bad.append("integrity " + repr(ic[:5]))
for q in ["select * from t order by a", "select * from u order by k", "select rowid, * from s order by rowid",
          "select a from t indexed by tb order by b, a", "select a from t indexed by tcb order by c, b desc, a",
          "select k from u indexed by uv order by v desc, k"]:
    try: x = o.execute(q).fetchall()
    except sqlite3.Error as e: x = "ERR " + str(e)
    y = r.execute(q).fetchall()
    if x != y: bad.append("differs: " + q)
print("SEED", seed, "BAD" if bad else "ok", " | ".join(stat), "|", "; ".join(bad))
