import sqlite3, subprocess, random, math, sys
S=sys.argv[1]; R=random.Random(int(sys.argv[2]) if len(sys.argv)>2 else 3)
vals=[R.uniform(-50,50) for _ in range(60)]+[R.uniform(0,1e6) for _ in range(30)]+[R.uniform(-1,1)*10**R.randint(-12,0) for _ in range(40)]+[0.5,1.0,2.0,10.0,1e-10,123.456,0.0,-0.0,1e300,-1e300]
fns=["exp","sin","cos","tan","atan","asin","acos","sqrt","ln","log10","log2","sinh","cosh","tanh","asinh","acosh","atanh","degrees","radians"]
ex=[]
for f in fns:
    for v in vals: ex.append("%s(%r)"%(f,v))
for _ in range(300):
    ex.append("pow(%r,%r)"%(R.uniform(0,100),R.uniform(-20,20))); ex.append("atan2(%r,%r)"%(R.uniform(-9,9),R.uniform(-9,9))); ex.append("mod(%r,%r)"%(R.uniform(-1e6,1e6),R.uniform(-100,100)))
    ex.append("pow(%r,%d)"%(R.uniform(-10,10),R.randint(-30,30))); ex.append("pow(%r,%r)"%(R.uniform(0.9,1.1),R.uniform(-1e4,1e4)))
c=sqlite3.connect(":memory:")
want=[c.execute("select "+e).fetchone()[0] for e in ex]
st=["create table r(i int, v)"]+["insert into r values (%d,%s)"%(i,e) for i,e in enumerate(ex)]
open("/dev/shm/m.st","w").write("\0".join(st)+"\0")
import os
for f in ("/dev/shm/m.db","/dev/shm/m.db-journal"):
    if os.path.exists(f): os.unlink(f)
subprocess.run([S+"/sqlf/sfrx.x","z","/dev/shm/m.db","/dev/shm/m.st"],capture_output=True)
got=dict(sqlite3.connect("/dev/shm/m.db").execute("select i,v from r").fetchall())
from collections import defaultdict
worst=defaultdict(float); exact=defaultdict(int); tot=defaultdict(int); bad={}
for i,e in enumerate(ex):
    f=e.split("(")[0]; a=got.get(i); b=want[i]; tot[f]+=1
    if a==b or (a is None and b is None): exact[f]+=1; continue
    if a is None or b is None or math.isinf(a) or math.isinf(b): worst[f]=float('inf'); bad[f]=(e,a,b); continue
    ulp=abs(a-b)/math.ulp(b) if b!=0 else abs(a)/5e-324
    if ulp>worst[f]: worst[f]=ulp; bad[f]=(e,a,b)
for f in sorted(tot): print("%-8s exact %3d/%3d worst %.1f ulp %s"%(f,exact[f],tot[f],worst[f], bad.get(f,"") if worst[f]>2 else ""))
