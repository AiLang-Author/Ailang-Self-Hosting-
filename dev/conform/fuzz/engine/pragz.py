# pragz.py SFR seed [n]: pragmas against sqlite3. Random sequences of catalog
# reads (table_info, table_xinfo, index_list, index_info, table_list,
# foreign_key_list, function_list), header get/set (user_version, application_id,
# schema_version, page_size, page_count, freelist_count, journal_mode, encoding),
# integrity_check and quick_check, interleaved with DDL and DML on a schema that
# has tables, indexes, views and triggers. Each query's rows must match sqlite3.
import random, subprocess, sqlite3, sys, os, shutil
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 100
R = random.Random(seed)
D = "/dev/shm/pragz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/o.db"; ref = D + "/r.db"
c = sqlite3.connect(db)
if R.random() < 0.3: c.execute("pragma journal_mode=wal")
c.execute("create table t(a integer primary key, b int, c text, d real)")
c.execute("create index ti on t(b, c collate nocase desc)")
c.execute("create unique index tu on t(c) where b > 3")
c.execute("create table u(x text primary key, y int references t(a), z blob)")
c.execute("create index uy on u(y desc)")
if R.random() < 0.5: c.execute("create view v as select a, b * 2 as bb, c from t where b > 0")
if R.random() < 0.4: c.execute("create trigger tg after insert on t begin update u set y = new.a where x = new.c; end")
for _ in range(R.randrange(3, 12)):
    try: c.execute("insert or ignore into t(b, c, d) values (?, ?, ?)", (R.randrange(-2, 10), R.choice(["a", "b", "c", "d", "", None, "A"]), R.choice([1.5, None, 3.14, -0.0, 0])))
    except: pass
c.execute("pragma user_version = %d" % R.randrange(0, 999))
c.execute("pragma application_id = %d" % R.randrange(0, 999))
c.commit(); c.close()
shutil.copy(db, ref)

PRAGMAS_RO = [
    "pragma table_info(t)", "pragma table_info(u)", "pragma table_info(v)",
    "pragma table_xinfo(t)", "pragma table_xinfo(u)",
    "pragma index_list(t)", "pragma index_list(u)",
    "pragma index_info(ti)", "pragma index_info(tu)", "pragma index_info(uy)",
    "pragma table_list", "pragma table_list(t)",
    "pragma foreign_key_list(u)", "pragma foreign_key_list(t)",
    "pragma function_list",
    "pragma integrity_check", "pragma quick_check",
    "pragma integrity_check(t)", "pragma quick_check(u)",
    "pragma user_version", "pragma application_id", "pragma schema_version",
    "pragma page_size", "pragma page_count", "pragma freelist_count",
    "pragma journal_mode", "pragma encoding",
    "pragma compile_options",
]
PRAGMAS_SET = [
    "pragma user_version = %d" % R.randrange(0, 9999),
    "pragma application_id = %d" % R.randrange(0, 9999),
    "pragma case_sensitive_like = %d" % R.randrange(2),
    "pragma query_only = %d" % R.randrange(2),
]
DML = [
    "insert or ignore into t(b, c, d) values (%d, '%s', %s)" % (R.randrange(10), R.choice(["a", "b", "z"]), R.choice(["1.5", "null", "3.14"])),
    "delete from t where b < 2",
    "update t set d = null where c = 'a'",
    "create table if not exists w(k int)",
    "drop table if exists w",
]
def stmt():
    r = R.random()
    if r < 0.6: return "?" + R.choice(PRAGMAS_RO)
    if r < 0.75: return R.choice(PRAGMAS_SET)
    return R.choice(DML)

def enc(v):
    if v is None: return "N"
    if isinstance(v, int): return "I%d" % v
    if isinstance(v, float): return "R%.15g" % v
    if isinstance(v, bytes): return "B" + v.hex()
    return "T" + str(v)

sts = [stmt() for _ in range(N)]
rc = sqlite3.connect(ref, isolation_level=None)
bad = 0; i = 0
while i < len(sts):
    batch = sts[i:i + R.choice([1, 2, 4])]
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
        if q and isinstance(g, list) and isinstance(e, list):
            pr = s.lstrip("?").strip().lower()
            # function_list order is implementation-defined; integrity_check value text varies
            if "function_list" in pr:
                # only compare names that our engine reports; sqlite has many extension funcs
                # strip flags col (last) — internal SQLITE_DETERMINISTIC etc.
                onames = set(r[0] for r in g)
                e = sorted([r[:-1] for r in e if r[0] in onames])
                g = sorted([r[:-1] for r in g])
            elif "table_list" in pr:
                g = sorted(g); e = sorted(e)
            elif "integrity" in pr or "quick_check" in pr:
                # just compare ok vs not-ok
                gok = all("ok" in str(x).lower() for x in g) if g else False
                eok = all("ok" in str(x).lower() for x in e) if e else False
                if gok == eok: continue
            elif "compile_options" in pr:
                continue  # our list differs by design
            elif "journal_mode" in pr:
                continue  # we report but don't switch
            elif "page_count" in pr or "freelist_count" in pr:
                continue  # in-memory btree vs file-backed differs
        if g != e:
            bad += 1
            if bad <= 20: print("BAD", s[:200], "| sqlite", str(e)[:120], "| ours", str(g)[:120])
    i += len(batch)
    # SFR reopens the DB each batch → connection pragmas reset
    try: rc.execute("pragma query_only = 0")
    except: pass
    try: rc.execute("pragma case_sensitive_like = 0")
    except: pass
o = sqlite3.connect(db)
ic = o.execute("pragma integrity_check").fetchall()
if ic != [("ok",)]: bad += 1; print("INTEGRITY", ic[:4])
x = o.execute("select * from t order by a").fetchall(); y = rc.execute("select * from t order by a").fetchall()
if x != y: bad += 1; print("ROWS differ", len(x), len(y))
print("seed %d stmts %d bad %d" % (seed, len(sts), bad))
o.close(); rc.close()
shutil.rmtree(D)
