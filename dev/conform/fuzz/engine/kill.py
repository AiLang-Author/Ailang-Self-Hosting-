import subprocess, random, time, os, sqlite3, sys
T1 = sys.argv[1]; W = sys.argv[2]; N = int(sys.argv[3]); os.makedirs(W, exist_ok=True)
def rm(p):
    for f in (p, p+'-wal', p+'.building', p+'-journal'):
        if os.path.exists(f): os.remove(f)
def chk(db, expect_contig):
    c = sqlite3.connect(db)
    ic = c.execute('pragma integrity_check').fetchone()[0]
    rows = [r[0] for r in c.execute('select a from t order by a')]; c.close()
    ok = ic == 'ok' and (not expect_contig or rows == list(range(1, len(rows)+1)))
    return ok, ic, len(rows)
res = {}
for trial in range(N):
    kind = ['plain', 'indexed', 'mixed'][trial % 3]
    db = os.path.join(W, 'k%d.db' % trial); rm(db)
    mk = ["create table t(a integer primary key, b text, c int)"]
    if kind == 'indexed': mk.append("create index tb on t(b)")
    st = []
    for i in range(1, 1201):
        st.append("insert into t values (%d,'v%06d',%d)" % (i, i, i % 7))
        if kind == 'mixed' and i % 50 == 0: st.append("update t set c = c + 1 where a = %d" % (i - 10))
    subprocess.run([T1, 'y', db] + mk, capture_output=True)
    p = subprocess.Popen([T1, 'y', db] + st, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(random.uniform(0.05, 2.5 if kind != 'plain' else 0.6))
    p.kill(); p.wait()
    ok, ic, n = chk(db, True)
    # our engine reopens and writes, then sqlite3 checks again
    r = subprocess.run([T1, 'y', db, "insert into t values (99999,'after',0)", "?select count(*) from t"], capture_output=True, text=True, timeout=120)
    ok2, ic2, n2 = chk(db, False)
    good = ok and ok2 and n2 == n + 1 and 'DONE' in r.stdout
    res.setdefault(kind, []).append(good)
    print(trial, kind, 'rows', n, 'int', ic, 'after-reopen', ic2, n2, 'OK' if good else 'FAIL', 'leftover.building' if os.path.exists(db+'.building') else '', flush=True)
    rm(db)
print({k: '%d/%d' % (sum(v), len(v)) for k, v in res.items()})
