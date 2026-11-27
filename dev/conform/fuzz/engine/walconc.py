import sqlite3, subprocess, os, sys, shutil, time, threading, random, signal
# walconc.py SFR run|kill|fresh  (fresh: run, with a cache-free reader)
SFR = sys.argv[1]; mode = sys.argv[2]; D = "/dev/shm/walc%d" % os.getpid(); shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
db = D + "/c.db"
c = sqlite3.connect(db, isolation_level=None, timeout=10); c.execute("pragma journal_mode=wal")
c.execute("create table t(a integer primary key, who text, v int)"); c.execute("create index tv on t(v)")
N = int(os.environ.get("N", "1500"))
st = []
for i in range(N):
    if i % 50 == 25: st += ["begin", "insert into t values (%d, 'ours', %d)" % (100000 + i, i), "update t set v = v + 1 where a = %d" % (100000 + i), "commit"]
    else: st.append("insert into t values (%d, 'ours', %d)" % (100000 + i, i))
open(D + "/st", "w").write("\0".join(st) + "\0")
pr = subprocess.Popen([SFR, "z", db, D + "/st"], stdout=subprocess.PIPE, text=True)
errs = {}
def sq():
    k = sqlite3.connect(db, isolation_level=None, timeout=10)
    for i in range(N):
        for t in range(50):
            try: k.execute("insert into t values (?, 'sqlite3', ?)", (200000 + i, i)); break
            except sqlite3.OperationalError as e: errs[str(e)] = errs.get(str(e), 0) + 1; time.sleep(0.002)
    k.close()
def rd():
    k = sqlite3.connect(db, isolation_level=None, timeout=10); last = 0; bad = 0
    while pr.poll() is None:
        if mode == "fresh":
            # A new connection has no page cache, so every page comes through
            # the snapshot it takes. A reused connection keeps its cache while
            # the index header is unchanged and would hide a bad snapshot.
            k.close(); k = sqlite3.connect(db, isolation_level=None, timeout=10); k.execute("begin")
        n = k.execute("select count(*) from t").fetchone()[0]
        ic = k.execute("pragma quick_check").fetchone()[0]
        if mode == "fresh": k.execute("commit")
        if n < last or ic != "ok": bad += 1
        last = n
    errs["reader_bad"] = bad
th = [threading.Thread(target=sq), threading.Thread(target=rd)]
for t in th: t.start()
if mode == "kill":
    time.sleep(random.uniform(0.05, 0.5)); pr.send_signal(signal.SIGKILL)
out = pr.communicate()[0]
for t in th: t.join()
acked = sum(1 for l in out.splitlines() if l == "S 1")
k = sqlite3.connect(db)
ours = k.execute("select count(*) from t where who='ours'").fetchone()[0]; theirs = k.execute("select count(*) from t where who='sqlite3'").fetchone()[0]
ic = k.execute("pragma integrity_check").fetchone()[0]
print([l for l in out.splitlines() if l.startswith("S 0")][:3]); print(mode, "ours", ours, "theirs", theirs, "acked-stmts", acked, "integrity", ic, "errs", errs)
shutil.rmtree(D, ignore_errors=True)
