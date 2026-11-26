import subprocess, sqlite3, time, os, collections, sys
T1=os.environ['FZBIN']  # sql_file_run binary
db='/dev/shm/conc3.db'; idx=len(sys.argv)>1
for f in (db, db+'-journal'):
    if os.path.exists(f): os.remove(f)
mk=["create table t(a integer primary key, b text)"]+(["create index tb on t(b)"] if idx else [])
subprocess.run([T1,'y',db]+mk,capture_output=True)
N=600 if idx else 2000
st=["insert into t values (%d,'%s')"%(i,'x'*(i%300)) for i in range(1,N+1)]
t0=time.time()
p=subprocess.Popen([T1,'y',db]+st,stdout=subprocess.PIPE,text=True)
res=collections.Counter(); last=-1; nonmono=0
while p.poll() is None:
    try:
        c=sqlite3.connect(db,timeout=10)
        n=c.execute('select count(*) from t').fetchone()[0]
        ic=c.execute('pragma quick_check').fetchone()[0]
        c.close()
        res['ok' if ic=='ok' else 'BAD']+=1
        if n<last: nonmono+=1
        last=n
    except sqlite3.Error as e: res[str(e)]+=1
out,_=p.communicate()
print('index' if idx else 'plain', 'elapsed %.1f s'%(time.time()-t0), dict(res), 'nonmonotonic', nonmono, 'our errors', sum(1 for l in out.splitlines() if l.startswith('S 0')))
