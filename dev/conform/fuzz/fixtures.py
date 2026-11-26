# Build sqlite3-written fixtures for sql_file_run modes ext, mech, feat (+strict/partial).
import sqlite3, os, sys
d = sys.argv[1]
def mk(name, script):
    p = os.path.join(d, name)
    for s in ('', '-wal', '-shm', '-journal'):
        try: os.remove(p + s)
        except FileNotFoundError: pass
    c = sqlite3.connect(p); c.executescript(script); c.commit(); c.close()
mk('ext.db', """
create table p(k text primary key, v int);
create table u(v int);
create table q(a integer primary key, b int, c int);
create table lg(x int);
create index qb on q(b);
create trigger tq after insert on q begin insert into lg values (new.a); end;
insert into p values ('a', 1);
insert into u values (2);
insert into q values (2, 20, 200);
delete from lg;
""")
mk('mech.db', """
create table p(k text, v int);
create trigger pn before insert on p when new.v < 0 begin select raise(abort, 'neg'); end;
create table base(a int, b int);
create view v as select a, b from base;
create table lg2(a int, b int);
create trigger vi instead of insert on v begin insert into lg2 values (new.a, new.b); end;
""")
mk('feat.db', """
create table nc(c text collate nocase unique);
create table df(a int, b text default 'x', e int default (1+2));
create table ck(d int check (d > 0));
create table gn(a int, b int generated always as (a*2) virtual);
create table rp(a int, b text unique on conflict replace);
create table qq([b] int, `c` text);
create table cm(a int /* note */, b text);
create table w(a int, b int, primary key(b desc, a));
create table ic(a text);
create index ixc on ic(a collate nocase);
create table rt(c text collate rtrim unique);
create table uq(c text, unique(c collate nocase));
""")
mk('feat_strict.db', "create table st(a int) strict;")
mk('feat_partial.db', "create table ic(a text); create index ip on ic(a) where a > 0;")
print("fixtures ok")
