import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
if len(sys.argv)>1: os.environ['FZBIN']=sys.argv[1]
assert os.environ.get('FZBIN'), 'usage: k32.py BIN (or set FZBIN)'
import fuzz
tables={'t1':'c0 integer primary key, c1 real','u':'c0 integer primary key, c1 real check (c1 is null or c1>0)','v':'c0 integer primary key, c1 unique',
        'w':'c0 integer primary key, c1 not null default 5','x':'c0 integer primary key, c1 not null','y':'c0 integer primary key, c1',
        'z':'c0 integer primary key, c1 unique, c2 check (c2 is null or c2 > 0)','p':'c0 integer primary key, c1 default 3 not null','b':'c0 integer primary key, c1 text check (c1 is not null)'}
st=[]
for t,d in tables.items(): st.append(f'create table {t}({d})')
st.append("create table lg(v)"); st.append("create trigger ytr after insert on y begin insert into lg values (new.c0); end")
for t in tables:
    for verb in ('insert','insert or ignore','replace','insert or replace','insert or fail','insert or abort','insert or rollback'):
        for txn in (0,1):
            if txn: st.append('begin')
            st.append(f"{verb} into {t}(c0) values (-21), (0.5)")
            st.append(f"{verb} into {t}(c0, c1) select 40, 1 union all select 'q', 2")
            st.append(f"{verb} into {t}(c0, c1) values (60, 1), (61, 2), (62, 1)")
            st.append(f"{verb} into {t}(c0, c1) values (70, 1), (71, null)")
            st.append(f"?select c0, c1 from {t} order by 1")
            if txn: st.append('rollback')
            st.append(f'delete from {t}')
    for verb in ('update','update or ignore','update or replace','update or fail','update or abort','update or rollback'):
        st.append(f'insert into {t}(c0, c1) values (1, 7), (2, 8), (3, 9)')
        st.append('begin')
        st.append(f"{verb} {t} set c0 = case when c0 = 3 then 'bad' else c0 + 100 end"); st.append(f"?select c0 from {t} order by 1")
        st.append(f"{verb} {t} set c1 = case when c0 > 102 then 7 else c1 + 50 end"); st.append(f"?select c0, c1 from {t} order by 1"); st.append('commit');
        st.append(f"{verb} {t} set c1 = case when c1 > 56 then 7 else c1 + 50 end"); st.append(f"?select c0, c1 from {t} order by 1"); st.append(f"?select c0 from {t} order by 1"); st.append(f'delete from {t}')
st.append('?select * from lg')
A='/dev/shm/kA.db'; B='/dev/shm/kB.db'; fuzz.rm(A); fuzz.rm(B)
ref=fuzz.ref_run(A,st); got,done,rc,tail=fuzz.our_run(B,st)
bad=0
for i,s in enumerate(st):
    x=ref[i]; y=got[i] if i<len(got) else None
    same = x==y or (x and y and x[0]=='Q'==y[0] and fuzz.norm_q(x[1])==fuzz.norm_q(y[1])) or (x and y and x[0]=='S'==y[0] and x[1]==y[1])
    if not same:
        bad+=1
        if bad<=2: print("!!",s,"\n   sqlite3",x,"\n   ours   ",y,"\n   ctx:", st[max(0,i-9):i])
print('stmts',len(st),'mismatch',bad,'done',done, 'integrity', fuzz.integrity(B))
