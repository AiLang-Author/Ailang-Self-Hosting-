# ccz.py SFR: column resolution cache cases against sqlite3: self-joins with
# aliases, USING / NATURAL, correlated subqueries reusing names, views,
# compounds, ambiguity, and triggers whose NEW/OLD names match columns,
# before and after writes that fire them.
import sqlite3,subprocess,os,sys,shutil
SFR=sys.argv[1]
D="/dev/shm/ccz%d"%os.getpid(); os.makedirs(D,exist_ok=True)
setup=["create table t(a integer primary key, b, c)","create table u(a, b, d)","create table log(x, y, z)",
 "insert into t(b,c) values "+",".join("(%d,'c%d')"%(i%7,i) for i in range(60)),
 "insert into u values "+",".join("(%d,%d,'d%d')"%(i,i%5,i) for i in range(40)),
 "create view v as select a, b as bb, c from t where a < 30",
 "create trigger tr after update on t begin insert into log select new.a, old.b, (select count(*) from u where u.b = new.b); end",
 "create trigger tr2 before insert on log when new.x > 1000 begin select raise(ignore); end"]
qs=["select x.a, y.a, x.b from t x join t y on x.b = y.b and x.a < y.a where x.a < 10 order by 1,2",
 "select a, b, d from t join u using (a) order by a",
 "select * from t natural join u order by a",
 "select a, (select count(*) from u where u.b = t.b) from t order by a",
 "select a, (select count(*) from u where b = t.b and a > t.a) from t order by a",
 "select b, (select max(a) from t where b = u.b) from u order by a",
 "select bb, count(*) from v group by bb order by 1",
 "select a from t where b = 3 union select a from u where b = 3 order by 1",
 "select t.a, u.a from t, u where t.a = u.a and t.b = u.b order by 1",
 "select a from t, u",
 "select count(*) from t where exists (select 1 from u where u.a = t.a and u.b = t.b)",
 "select a, b from (select a, b from t where a < 5) where b > 0 order by a",
 "select x.a from t x where x.b in (select b from u where d like 'd1%') order by 1",
 "select a, b, c from t where a in (select a from t where b = (select b from t where a = 3)) order by a"]
writes=["update t set b = b + 1 where a < 20","update t set c = c || 'x' where b = 2","insert into log values(5000, 1, 1)"]
post=["select count(*), sum(x), sum(y), sum(z) from log","select x, y, z from log order by x, y, z","select a, b, c from t order by a"]
db=D+"/o.db"; ref=D+"/r.db"
r=sqlite3.connect(ref,isolation_level=None)
for s in setup: r.execute(s)
allq=setup+["?"+q for q in qs]+writes+["?"+q for q in qs]+["?"+q for q in post]
open(D+"/s","w").write("\0".join(allq)+"\0")
out=subprocess.run([SFR,"z",db,D+"/s"],capture_output=True,text=True).stdout
res=[];cur=None
for l in out.split("\n"):
    if l=="QOK": cur=[]
    elif l.startswith("QERR"): res.append(("ERR",l)); cur="skip"
    elif l=="QEND":
        if cur!="skip": res.append(cur)
        cur=None
    elif l.startswith("R ") and isinstance(cur,list): cur.append(l[2:])
exp=[]
def run(q):
    try: return r.execute(q).fetchall()
    except Exception as e: return ("ERR",str(e))
for q in qs: exp.append(run(q))
for w in writes: r.execute(w)
for q in qs+post: exp.append(run(q))
bad=0
for q,e,o in zip(qs+qs+post,exp,res):
    if isinstance(e,tuple) or isinstance(o,tuple):
        if not (isinstance(e,tuple) and isinstance(o,tuple)): bad+=1; print("ERR?",q,e,o)
        continue
    if len(e)!=len(o): bad+=1; print("COUNT",q,len(e),len(o)); continue
    for er,orow in zip(e,o):
        f=orow.replace("\\x1f","\x1f").split("\x1f")
        for ev,ov in zip(er,f):
            if isinstance(ev,int) and ov!="I%d"%ev: bad+=1; print("VAL",q,er,orow); break
        else: continue
        break
print("cache cases",len(qs)*2+len(post),"results",len(res),"bad",bad)
shutil.rmtree(D)
