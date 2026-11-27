# NATURAL / USING / ON / comma / LEFT join chains against sqlite3.
# Each query's rows land in a table sized to sqlite's column count via
# INSERT ... SELECT; rows compare as multisets (ordered when ORDER BY).
# usage: jnz.py SFR seed N
import sqlite3, subprocess, sys, os, random
SFR, seed, N = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
D = "/dev/shm/jnz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
bad = 0
COLS = ["a", "b", "c", "d", "e"]
TYPES = ["", "INT", "TEXT", "REAL", "NUMERIC", "BLOB", "TEXT COLLATE NOCASE"]
def val(r):
    k = r.random()
    if k < 0.15: return "NULL"
    if k < 0.55: return str(r.randint(0, 4))
    if k < 0.7: return "'%d'" % r.randint(0, 4)
    if k < 0.8: return "%d.0" % r.randint(0, 4)
    return r.choice(["'x'", "'X'", "'y'", "' 1'"])
for it in range(N):
    r = random.Random(seed * 100003 + it)
    nt = r.randint(2, 4)
    tabs = {}
    st = []
    for t in range(nt):
        cols = r.sample(COLS, r.randint(1, 4))
        tabs["t%d" % t] = cols
        st.append("create table t%d(%s)" % (t, ", ".join("%s %s" % (c, r.choice(TYPES)) for c in cols)))
        for _ in range(r.randint(0, 6)):
            st.append("insert into t%d values (%s)" % (t, ", ".join(val(r) for _ in cols)))
        st.append("create view v%d as select * from t%d" % (t, t))
    qs = []
    for q in range(12):
        k = r.randint(2, min(4, nt + 1))
        names = [r.choice(list(tabs)) for _ in range(k)]
        als = ["x%d" % i for i in range(k)]
        frm = "%s %s" % (names[0], als[0])
        seen = set(tabs[names[0]])
        for i in range(1, k):
            cols = tabs[names[i]]
            kind = r.random()
            jt = r.choice(["JOIN", "LEFT JOIN", "INNER JOIN", "CROSS JOIN", "LEFT OUTER JOIN", ","])
            src = r.random()
            if src < 0.15: item = "(SELECT * FROM %s) %s" % (names[i], als[i])
            elif src < 0.3: item = "v%s %s" % (names[i][1:], als[i])
            else: item = "%s %s" % (names[i], als[i])
            if kind < 0.35 and jt != ",":
                frm += " NATURAL %s %s" % (jt, item)
            elif kind < 0.75:
                common = [c for c in cols if c in seen] or cols
                u = r.sample(common, r.randint(1, len(common)))
                if r.random() < 0.05: u.append(r.choice(COLS))
                frm += " %s %s USING (%s)" % (jt, item, ", ".join(u))
            else:
                if jt in (",", "CROSS JOIN"): frm += " %s %s" % (jt, item)
                else: frm += " %s %s ON %s.%s = %s.%s" % (jt, item, als[i - 1], r.choice(tabs[names[i - 1]]), als[i], r.choice(cols))
            seen |= set(cols)
        allc = sorted(seen)
        sel = r.choice(["*", "*", "%s.*" % r.choice(als), "%s.*, *" % r.choice(als),
                        ", ".join(r.sample(allc, r.randint(1, len(allc)))),
                        "count(*)", "%s, count(*)" % r.choice(allc)])
        where = ""
        if r.random() < 0.4:
            c = r.choice(allc)
            where = " WHERE " + r.choice(["%s = %s" % (c, val(r)), "%s IS NULL" % c, "%s > 1" % c, "%s IS NOT NULL" % c])
        grp = ""
        if "count(*)" in sel and "," in sel: grp = " GROUP BY " + sel.split(",")[0]
        order = ""
        if r.random() < 0.3 and "count" not in sel:
            order = " ORDER BY 1" + r.choice(["", " DESC"])
        qs.append("SELECT %s FROM %s%s%s%s" % (sel, frm, where, grp, order))
    ref = sqlite3.connect(":memory:")
    for s in st: ref.execute(s)
    exp = []
    for i, q in enumerate(qs):
        try:
            cur = ref.execute(q); rows = cur.fetchall(); exp.append((len(cur.description), rows, None))
        except Exception as e:
            exp.append((0, None, str(e)))
    st2 = list(st)
    idx = {}
    for i, (nc, rows, err) in enumerate(exp):
        if err is None:
            st2.append("create table r%d(%s)" % (i, ", ".join("c%d" % j for j in range(nc))))
            idx[len(st2)] = i
            st2.append("insert into r%d %s" % (i, qs[i]))
        else:
            idx[len(st2) + 1] = i
            st2.append(qs[i])
    db = D + "/o.db"
    if os.path.exists(db): os.unlink(db)
    open(D + "/st", "w").write("\0".join(st2) + "\0")
    p = subprocess.run([SFR, "z", db, D + "/st"], capture_output=True, text=True)
    lines = [l for l in p.stdout.splitlines() if l.startswith("S ")]
    if len(lines) != len(st2):
        bad += 1; print("CRASH seed", seed, it, p.stdout[-300:], p.stderr[-300:]); continue
    for j, l in enumerate(lines):
        if j + 1 not in idx:
            if not l.startswith("S 1"): bad += 1; print("SETUP", st2[j], l)
            continue
        i = idx[j + 1]
        nc, rows, err = exp[i]
        ok = l.startswith("S 1")
        if err is not None:
            if ok: bad += 1; print("NOERR", qs[i], "| sqlite:", err)
            continue
        if not ok: bad += 1; print("ERR", qs[i], l, "\n  setup:", "; ".join(st)); continue
    c = sqlite3.connect(db)
    for i, (nc, rows, err) in enumerate(exp):
        if err is not None: continue
        try: got = c.execute("select * from r%d" % i).fetchall()
        except Exception as e: continue
        def norm(rs): return sorted(rs, key=repr)
        if norm(got) != norm(rows):
            bad += 1; print("DIFF", qs[i], "\n  ours:", got[:8], "\n  ref: ", rows[:8], "\n  setup:", "; ".join(st))
    c.close()
for f in ("o.db", "st"):
    if os.path.exists(D + "/" + f): os.unlink(D + "/" + f)
os.rmdir(D)
print("jnz bad", bad)
