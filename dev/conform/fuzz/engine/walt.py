import sqlite3, subprocess, os, sys, shutil, time
SFR = sys.argv[1]; D = "/dev/shm/walt"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
def run(db, stmts, wait_marker=None):
    open(D + "/st", "w").write("\0".join(stmts) + "\0")
    return subprocess.run([SFR, "z", db, D + "/st"], capture_output=True, text=True, timeout=300)
def rows(out): return [l for l in out.splitlines() if l.startswith(("R ", "S ", "QERR"))]
ok = True
# (a) leftover WAL, we are alone
db = D + "/a.db"
c = sqlite3.connect(db); c.execute("pragma journal_mode=wal"); c.execute("pragma wal_autocheckpoint=0")
c.execute("create table t(a integer primary key, b text)"); c.executemany("insert into t values (?, ?)", [(i, "x%d" % i) for i in range(500)]); c.commit()
for f in ("", "-wal", "-shm"): shutil.copy(db + f, D + "/a2.db" + f)
c.close()
p = run(D + "/a2.db", ["?select count(*), sum(a) from t", "insert into t values (1000, 'ours')", "?select count(*) from t"])
print("(a)", rows(p.stdout), p.stderr.strip())
c = sqlite3.connect(D + "/a2.db")
r = (c.execute("pragma journal_mode").fetchone(), c.execute("pragma integrity_check").fetchone(), c.execute("select count(*) from t").fetchone())
print("(a) sqlite3 sees", r); ok &= r == (("wal",), ("ok",), (501,))
c.close()
# (b) concurrent: sqlite3 connection open in WAL mode, both write
db = D + "/b.db"
c = sqlite3.connect(db, isolation_level=None, timeout=5); c.execute("pragma journal_mode=wal")
c.execute("create table t(a integer primary key, b text)"); c.execute("create index tb on t(b)")
c.execute("insert into t values (1, 'sqlite3')")
st = ["?select a, b from t order by a", "insert into t values (2, 'ours')", "!600", "?select a, b from t order by a", "insert into t values (4, 'ours2')", "update t set b = 'upd' where a = 1", "!600", "?select count(*) from t"]
open(D + "/st", "w").write("\0".join(st) + "\0")
pr = subprocess.Popen([SFR, "z", db, D + "/st"], stdout=subprocess.PIPE, text=True)
time.sleep(0.3)
got = c.execute("select a, b from t order by a").fetchall(); print("(b) sqlite3 after our insert:", got); ok &= got == [(1, "sqlite3"), (2, "ours")]
c.execute("insert into t values (3, 'sqlite3b')")
# (c) hold a read transaction while we commit
c2 = sqlite3.connect(db, isolation_level=None); c2.execute("begin"); snap = c2.execute("select count(*) from t").fetchone()
time.sleep(0.7)
out = pr.communicate()[0]
print("(b) ours:", rows(out))
after = c2.execute("select count(*) from t").fetchone(); c2.execute("commit")
print("(c) reader snapshot", snap, "kept", after); ok &= snap == after
fin = c.execute("select a, b from t order by a").fetchall(); print("(b) final", fin, c.execute("pragma integrity_check").fetchone())
ok &= fin == [(1, "upd"), (2, "ours"), (3, "sqlite3b"), (4, "ours2")]
# (d) many commits: checkpoint + restart, with sqlite3 still connected
st = ["insert into t(b) values ('n%d')" % i for i in range(2500)] + ["?select count(*) from t"]
p = run(db, st)
print("(d)", rows(p.stdout)[-2:], "wal bytes", os.path.getsize(db + "-wal"))
r = (c.execute("select count(*) from t").fetchone(), c.execute("pragma integrity_check").fetchone())
print("(d) sqlite3 sees", r); ok &= r == ((2504,), ("ok",))
c.execute("insert into t(b) values ('last')"); c.close()
c = sqlite3.connect(db); print("(e) reopen", c.execute("select count(*) from t").fetchone(), c.execute("pragma integrity_check").fetchone(), c.execute("pragma journal_mode").fetchone())
print("ALL OK" if ok else "FAILED")
