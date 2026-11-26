import sqlite3, subprocess, os, sys, shutil, time
SFR = sys.argv[1]; D = "/dev/shm/walt"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
db = D + "/b.db"
c = sqlite3.connect(db, isolation_level=None, timeout=5); c.execute("pragma journal_mode=wal")
c.execute("create table t(a integer primary key, b text)")
c.execute("insert into t values (1, 'sqlite3')")
st = ["?select a from t order by a", "!500", "?select a from t order by a", "insert into t values (5,'o')", "!500", "?select a from t order by a"]
open(D + "/st", "w").write("\0".join(st) + "\0")
pr = subprocess.Popen([SFR, "z", db, D + "/st"], stdout=subprocess.PIPE, text=True)
time.sleep(0.25); c.execute("insert into t values (2, 'sqlite3')")
time.sleep(0.5); print("sq sees", c.execute("select a from t").fetchall()); c.execute("insert into t values (3, 'x')")
print(pr.communicate()[0])
print(c.execute("select a from t").fetchall())
