import sys,os,sqlite3,subprocess
os.environ['FZBIN']=sys.argv[1]; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fuzz
stmts=sys.argv[2:]
A='/dev/shm/cA.db';B='/dev/shm/cB.db';fuzz.rm(A);fuzz.rm(B)
r=fuzz.ref_run(A,stmts); g,done,rc,tail=fuzz.our_run(B,stmts)
for i,s in enumerate(stmts):
    x=r[i] if i<len(r) else None; y=g[i] if i<len(g) else ('CRASHED rc=%d'%rc,)
    mark='  ' if x==y or (x and y and x[0]=='Q' and y[0]=='Q' and fuzz.norm_q(x[1])==fuzz.norm_q(y[1])) or (x and y and x[0]=='S' and y[0]=='S' and x[1]==y[1]) else '!!'
    print(mark,s); 
    if mark=='!!': print('     sqlite3:',x); print('     ours:   ',y)
if done:
    print('   integrity(ours):',fuzz.integrity(B))
    c=sqlite3.connect(A); tabs=[t for (t,) in c.execute("select name from sqlite_schema where type='table'")]; c.close()
    try:
        da,db=fuzz.dump(A,tabs),fuzz.dump(B,tabs)
        for t in tabs:
            if da[t]!=db[t]: print('   FILE ROWS DIFFER',t,'\n     sqlite3:',da[t],'\n     ours:   ',db[t])
    except Exception as e: print('   dump error',e)
