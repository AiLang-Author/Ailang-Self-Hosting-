import subprocess, sqlite3, time, os, collections, sys
T1=os.environ['FZBIN']  # sql_file_run binary
db='/dev/shm/conc.db'
def clean():
    for f in (db, db+'-wal', db+'-shm', db+'-journal', db+'.building'):
        if os.path.exists(f): os.remove(f)
clean()
subprocess.run([T1,'y',db,"create table t(a integer primary key, b text)", "create index tb on t(b)"],capture_output=True)
N=1500
st=["insert into t values (%d,'ours')"%i for i in range(1,N+1)]
p=subprocess.Popen([T1,'y',db]+st,stdout=subprocess.PIPE,text=True)
time.sleep(0.2); E=collections.Counter(); ok=0; reads=[]
for k in range(40):
    try:
        c=sqlite3.connect(db,timeout=10)
        c.execute("insert into t values (%d,'sqlite3')"%(100000+k)); c.commit()
        reads.append(c.execute('select count(*) from t').fetchone()[0])
        c.close(); ok+=1
    except sqlite3.Error as e: E[str(e)]+=1
    time.sleep(0.01)
out,_=p.communicate()
errs=collections.Counter(l for l in out.splitlines() if l.startswith('S 0'))
c=sqlite3.connect(db)
print('sqlite3 committed', ok, 'sqlite3 errors', dict(E))
print('our statement errors', dict(errs))
ours=c.execute("select count(*) from t where b='ours'").fetchone()[0]; theirs=c.execute("select count(*) from t where b='sqlite3'").fetchone()[0]
print('integrity', c.execute('pragma integrity_check').fetchone()[0], '| ours kept', ours, 'of', N-sum(errs.values()), '| sqlite3 kept', theirs, 'of', ok)
print('reads monotonic:', reads==sorted(reads), 'journal left:', os.path.exists(db+'-journal'))
