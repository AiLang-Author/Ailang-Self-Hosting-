import subprocess, sqlite3, sys, os, threading, time
SFR=sys.argv[1]; db="/dev/shm/tp.db"
for f in (db, db+"-journal"):
    if os.path.exists(f): os.unlink(f)
st=["create table m(x int)",
    "create temp table t(a int, b text unique)",
    "insert into t values (1, 'one'), (2, 'two')",
    "create temp view tv as select a from t",
    "create temp trigger tr after insert on m begin insert into t values (new.x, 'trig' || new.x); end",
    "create index ti on t(a)",
    "insert into m values (5)",
    "?select a, b from t order by a",
    "?select type, name from sqlite_temp_master order by name",
    "?select type, name from sqlite_master order by name",
    "begin", "create temp table z(x)", "rollback",
    "create table z(y int)", "insert into z values (9)",
    "create table temp.q(k)", "insert into temp.q values (7)", "?select k from q", "?select x from main.m",
    "drop table t", "?select count(*) from sqlite_temp_master",
    "create temp table t2(c)", "insert into t2 values (42)",
    "?select 'before reload', c from t2",
]
open("/dev/shm/tp.st","w").write("\0".join(st)+"\0")
p=subprocess.run([SFR,"z",db,"/dev/shm/tp.st"],capture_output=True,text=True)
print(p.stdout)
c=sqlite3.connect(db)
print("file objects:", c.execute("select type,name from sqlite_master order by name").fetchall())
print("integrity:", c.execute("pragma integrity_check").fetchall(), "m:", c.execute("select * from m").fetchall(), "z:", c.execute("select * from z").fetchall())
