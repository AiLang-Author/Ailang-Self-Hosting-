# upsz.py SFR seed [nstmt]: UPSERT (INSERT ... ON CONFLICT [target] [WHERE]
# DO NOTHING | DO UPDATE SET ... [WHERE], several clauses, INSERT ... SELECT)
# and RETURNING on INSERT / UPDATE / DELETE, against sqlite3. A random DML
# stream runs a few statements per process on our file and on a sqlite3
# reference: each statement's ok/error, every RETURNING row, changes(), a
# trigger log table, the final rows and integrity_check must match.
import random, subprocess, sqlite3, sys, os, shutil
SFR = sys.argv[1]; seed = int(sys.argv[2]); ns = int(sys.argv[3]) if len(sys.argv) > 3 else 120
R = random.Random(seed)
D = "/dev/shm/upsz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/o.db"; ref = D + "/r.db"
c = sqlite3.connect(db)
if R.random() < 0.3: c.execute("pragma journal_mode=wal")
comp = R.random() < 0.5
c.execute("create table t(a integer primary key, b int unique, c text collate nocase, d, e int default 7%s)" % (", unique(d, e)" if comp else ""))
if R.random() < 0.6: c.execute("create unique index tc on t(c)")
if R.random() < 0.3: c.execute("create index td on t(d, b)")
c.execute("create table log(n integer primary key, ev text, x, y)")
trig = R.random() < 0.5
if trig:
    for ev, body in [("before insert", "new.a, new.b"), ("after insert", "new.a, new.b"), ("before update", "old.b, new.b"),
                     ("after update", "old.a, new.c"), ("after delete", "old.a, old.c")]:
        if R.random() < 0.7:
            c.execute("create trigger \"g %s\" %s on t begin insert into log(ev, x, y) values ('%s', %s); end" % (ev, ev, ev, body))
def val(kind):
    r = R.random()
    if r < 0.1: return "null"
    if kind == "b": return str(R.randrange(0, 12))
    if kind == "c": return R.choice(["'a'", "'A'", "'b'", "'B'", "'c'", "'dd'", "'x'", "'X'", "''"])
    if kind == "d": return R.choice(["1", "2", "1.5", "'1'", "'p'", "2.25", "-0.5"])
    return str(R.randrange(5, 9))
for _ in range(R.choice([0, 5, 15])):
    c.execute("insert or ignore into t(b, c, d, e) values (%s, %s, %s, %s)" % (val("b"), val("c"), val("d"), val("e")))
c.commit(); c.close()
shutil.copy(db, ref)
TARGETS = ["(a)", "(b)", "(c)", "(b)", ""] + (["(d, e)", "(e, d)"] if comp else []) + ["(c collate nocase)"]
SETX = ["b = excluded.b", "b = b + 1", "b = excluded.b + 100", "c = excluded.c || c", "c = upper(excluded.c)", "d = coalesce(excluded.d, d)",
        "e = e + 1", "d = 'u'", "b = null", "c = t.c || '!'", "e = excluded.e * 2", "(b, c) = (excluded.b + 50, 'rv')"]
WH = ["b > 3", "excluded.b < 6", "c <> 'a'", "d is not null", "e = 7", "t.b is not excluded.b", "excluded.c = c"]
RET = ["*", "a", "a, b, c", "rowid, b * 2", "c || 'x' as z", "a, d, e", "typeof(d), d", "b, excluded_ok"]
def ret():
    r = R.choice(RET)
    if r == "b, excluded_ok": r = "b, 1"
    return " returning " + r
def upsert():
    out = ""; k = R.choice([1, 1, 1, 2, 3])
    for i in range(k):
        tg = R.choice(TARGETS)
        if i < k - 1 and tg == "": tg = "(b)"
        if tg and R.random() < 0.15: tg += " where %s" % R.choice(["b > 2", "c is not null"])
        if R.random() < 0.3: out += " on conflict%s do nothing" % (" " + tg if tg else "")
        else:
            st = ", ".join(R.sample(SETX, R.choice([1, 1, 2])))
            w = " where " + R.choice(WH) if R.random() < 0.3 else ""
            out += " on conflict%s do update set %s%s" % (" " + tg if tg else "", st, w)
    return out
def row(): return "(%s, %s, %s, %s)" % (val("b"), val("c"), val("d"), val("e"))
def stmt():
    r = R.random()
    rt = ret() if R.random() < 0.45 else ""
    if r < 0.5:
        o = R.choice(["", "", "", "or replace ", "or ignore ", "or abort ", "or fail "])
        rows = ", ".join(row() for _ in range(R.choice([1, 1, 1, 2, 3])))
        ups = upsert() if R.random() < 0.75 else ""
        if R.random() < 0.15:
            s = "insert %sinto t(b, c, d, e) select b + %d, c || 'k', d, e from t where %s%s%s" % (o, R.randrange(1, 4), R.choice(["true", "b > 4", "a % 2 = 0"]), ups, rt)
        elif R.random() < 0.1:
            s = "insert %sinto t(a, b, c) values (%d, %s, %s)%s%s" % (o, R.randrange(1, 12), val("b"), val("c"), ups, rt)
        else:
            s = "insert %sinto t(b, c, d, e) values %s%s%s" % (o, rows, ups, rt)
    elif r < 0.72:
        s = "update %st set %s where %s%s" % (R.choice(["", "", "or replace ", "or ignore "]), R.choice(["b = %s" % val("b"), "c = %s" % val("c"), "d = %s" % val("d"), "e = e + 1", "b = b + 1"]),
                                              R.choice(["b > %d" % R.randrange(10), "c = %s" % val("c"), "a = %d" % R.randrange(1, 20), "d is null", "true"]), rt)
    elif r < 0.85:
        s = "delete from t where %s%s" % (R.choice(["b > %d" % R.randrange(12), "c = %s" % val("c"), "a %% 3 = %d" % R.randrange(3), "e > 7"]), rt)
    elif r < 0.93:
        return "?select changes()"
    else:
        return "?select a, b, c, d, e from t order by a"
    return ("?" + s) if rt else s
def enc(v):
    if v is None: return "N"
    if isinstance(v, int): return "I%d" % v
    if isinstance(v, float): return "R%.3f" % v
    if isinstance(v, bytes): return "B" + v.hex()
    return "T" + v
sts = [stmt() for _ in range(ns)]
rc = sqlite3.connect(ref, isolation_level=None)
bad = 0; i = 0
while i < len(sts):
    batch = sts[i:i + R.choice([1, 3, 6])]
    open(D + "/q", "w").write("".join(s + "\0" for s in batch))
    out = subprocess.run([SFR, "z", db, D + "/q"], capture_output=True, text=True, errors="replace", timeout=300)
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
        except sqlite3.Error as ex: e = "err"
        if q and isinstance(g, list) and isinstance(e, list) and not s.startswith("?insert") and not s.startswith("?select"):
            g = sorted(g); e = sorted(e)  # UPDATE / DELETE RETURNING order is unspecified
        if g != e:
            bad += 1
            if bad <= 20: print("BAD", s[:200], "| sqlite", str(e)[:150], "| ours", str(g)[:150])
    i += len(batch)
    # SFR reopens the DB each batch → connection state resets
    try: rc.execute("delete from t where 0")  # reset changes() to 0
    except: pass
o = sqlite3.connect(db)
ic = o.execute("pragma integrity_check").fetchall()
if ic != [("ok",)]: bad += 1; print("INTEGRITY", ic[:4])
for tq in ("select * from t order by a", "select ev, x, y from log order by n"):
    x = o.execute(tq).fetchall(); y = rc.execute(tq).fetchall()
    if x != y: bad += 1; print("DIFFER", tq, len(x), len(y), [r for r in x if r not in y][:3], [r for r in y if r not in x][:3])
print("seed %d trig %d comp %d stmts %d bad %d" % (seed, trig, comp, len(sts), bad))
o.close(); rc.close()
shutil.rmtree(D)
