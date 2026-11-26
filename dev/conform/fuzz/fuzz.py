#!/usr/bin/env python3
"""Differential fuzzer: random schema + DML through sqlite3 (reference) and the
AILang SQLiteSQL engine (t1.x mode y), on real files.

Per seed, checks:
  1. every statement: success/failure agrees
  2. every query: same rows (multiset; ordered when ORDER BY is total)
  3. our file passes sqlite3 PRAGMA integrity_check
  4. our file's stored rows (read by sqlite3, with storage types) == reference
  5. reopen with our engine: dump matches reference
  6. sqlite3 writes more DML into our file: integrity still ok, rows still match
Variant 'own': our engine runs the CREATE statements too.
Variant 'ext': sqlite3 creates the schema, our engine then opens it.
Stops a seed at the first divergence and prints a minimal report.
"""
import os, random, sqlite3, subprocess, sys, json

if __name__ == '__main__':
    BIN = sys.argv[1]; SEEDS = range(int(sys.argv[2]), int(sys.argv[3])); WORK = sys.argv[4]
else:
    BIN = os.environ.get('FZBIN'); SEEDS = range(0); WORK = os.environ.get('FZWORK', '/dev/shm/fzm')
VERBOSE = os.environ.get('V') == '1'
CLEAN = os.environ.get('PROFILE') == 'clean'
os.makedirs(WORK, exist_ok=True)

TEXTS = ["'a'", "'A'", "'b'", "'B'", "'a '", "'ab'", "'AB'", "''", "'zz'", "'b  '", "'Mixed'", "'mixed'"]
def lit(r, kind=None):
    k = kind or (r.choice(['i', 'i', 't', 't', 'n']) if CLEAN else r.choice(['i', 'i', 't', 't', 'n', 'r']))
    if k == 'i': return str(r.randint(-60, 60))
    if k == 't': return r.choice(TEXTS)
    if k == 'n': return 'null'
    return r.choice(['1.5', '2.0', '-3.25', '0.5', '10.0'])

class Gen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.tables = {}   # name -> dict(cols=[(name,type,coll,gen)], insertable=[...])
        self.views = []
        self.schema = []
        self.kinds = {}

    def col_def(self, name, r):
        typ = r.choice(['int', 'integer', 'text', 'text', 'int']) if CLEAN else r.choice(['int', 'integer', 'text', 'real', 'numeric', '', 'text', 'int'])
        self.kinds[(self.curtab, name)] = 't' if typ == 'text' else 'i'
        parts = [name] + ([typ] if typ else [])
        coll = None
        if typ in ('text', '') and r.random() < 0.35:
            coll = r.choice(['nocase', 'rtrim', 'binary'])
            parts.append('collate ' + coll)
        if r.random() < 0.2: parts.append('not null')
        if r.random() < 0.25:
            parts.append('default ' + r.choice(["'x'", '7', '(1+2)', 'null', '-4', "'dflt'"]))
        if r.random() < 0.2:
            parts.append(r.choice(['check (%s > -50)' % name, 'check (%s <> \'zz\')' % name,
                                   'check (%s is null or %s <> 13)' % (name, name)]))
        if r.random() < 0.15: parts.append('unique')
        return ' '.join(parts), coll

    def make_schema(self):
        r = self.r
        for ti in range(r.randint(1, 3)):
            tn = 't%d' % ti
            self.curtab = tn
            ncol = r.randint(2, 4)
            names = ['c%d' % i for i in range(ncol)]
            pkmode = r.choice(['none', 'ipk', 'textpk', 'composite', 'none'])
            defs, cols = [], []
            for i, n in enumerate(names):
                if i == 0 and pkmode == 'ipk':
                    defs.append('%s integer primary key' % n); cols.append((n, 'ipk', None, False)); continue
                if i == 0 and pkmode == 'ipk': pass
                if i == 0 and pkmode == 'textpk':
                    defs.append('%s text primary key' % n); cols.append((n, 'text', None, False)); continue
                d, coll = self.col_def(n, r)
                defs.append(d); cols.append((n, 'x', coll, False))
            if r.random() < 0.15:
                g = 'g'
                defs.append('%s int generated always as (%s * 2) virtual' % (g, names[-1] if True else ''))
                cols.append((g, 'gen', None, True))
            if pkmode == 'composite':
                a, b = names[0], names[1]
                defs.append('primary key (%s%s, %s)' % (b, r.choice(['', ' desc']), a))
            if r.random() < 0.15:
                defs.append('unique (%s%s)' % (names[-1], r.choice(['', ' collate nocase'])))
            self.schema.append('create table %s(%s)' % (tn, ', '.join(defs)))
            self.tables[tn] = dict(cols=cols, ins=[c[0] for c in cols if not c[3]])
            for k in range(r.randint(0, 2)):
                ic = r.sample([c[0] for c in cols if not c[3]], min(len(cols) - (1 if cols[-1][3] else 0), r.randint(1, 2)))
                spec = ', '.join(c + r.choice(['', '', ' desc', ' collate nocase']) for c in ic)
                self.schema.append('create %sindex %s_i%d on %s(%s)' % (r.choice(['', '', 'unique ']), tn, k, tn, spec))
        # log table + triggers
        self.schema.append('create table lg(ev text, v)')
        for tn, t in list(self.tables.items()):
            c = r.choice(t['ins'])
            if r.random() < 0.5:
                ev = r.choice(['insert', 'delete', 'update'])
                ref = 'old' if ev == 'delete' else 'new'
                when = r.choice(['', ' when %s.%s is not null' % (ref, c), ' when %s.%s > 0' % (ref, c)])
                self.schema.append("create trigger %s_tr after %s on %s%s begin insert into lg values ('%s', %s.%s); end"
                                   % (tn, ev, tn, when, ev, ref, c))
            if r.random() < 0.25:
                self.schema.append("create trigger %s_bi before insert on %s when new.%s = 13 begin select raise(abort, 'thirteen'); end"
                                   % (tn, tn, c))
        if r.random() < 0.4:
            tn = r.choice(list(self.tables))
            t = self.tables[tn]
            vc = t['ins'][:2]
            self.schema.append('create view v0 as select %s from %s' % (', '.join(vc), tn))
            self.views.append(('v0', tn, vc))
            if r.random() < 0.5:
                self.schema.append("create trigger v0_ins instead of insert on v0 begin insert into lg values ('vins', new.%s); end" % vc[0])
                self.views[-1] = ('v0', tn, vc, True)
        self.tables['lg'] = dict(cols=[('ev', 'x', None, False), ('v', 'x', None, False)], ins=['ev', 'v'])

    def dml(self, n):
        r = self.r
        out = []
        intx = False
        user = [t for t in self.tables if t != 'lg']
        for _ in range(n):
            tn = r.choice(user)
            t = self.tables[tn]
            k = r.random()
            if k < 0.45:
                cs = r.sample(t['ins'], r.randint(1, len(t['ins'])))
                rows = ', '.join('(%s)' % ', '.join(self.vlit(tn, c) for c in cs) for _ in range(r.randint(1, 3)))
                verb = 'insert' if CLEAN else r.choice(['insert', 'insert', 'insert', 'insert or replace', 'insert or ignore', 'replace'])
                out.append('%s into %s(%s) values %s' % (verb, tn, ', '.join(cs), rows))
            elif k < 0.62:
                c = r.choice(t['ins']); w = r.choice(t['ins'])
                val = self.vlit(tn, c) if CLEAN else r.choice([lit(r), '%s + 1' % c, "%s || 'q'" % c, 'null', 'abs(%s)' % c])
                out.append('update %s set %s = %s where %s' % (tn, c, val, self.cond(w)))
            elif k < 0.75:
                w = r.choice(t['ins'])
                out.append('delete from %s where %s' % (tn, self.cond(w)))
            elif k < 0.80 and self.views and len(self.views[0]) == 4:
                v = self.views[0]
                out.append('insert into v0 values (%s)' % ', '.join(lit(r) for _ in v[2]))
            elif k < 0.88:
                if not intx: out.append(r.choice(['begin', 'begin transaction', 'begin immediate'])); intx = True
                else: out.append(r.choice(['commit', 'end', 'rollback'])); intx = False
            else:
                out.append('?' + self.query(tn))
        if intx: out.append(r.choice(['commit', 'rollback']))
        return out

    def vlit(self, tn, c):
        r = self.r
        if not CLEAN: return lit(r)
        if tn == 'lg': return lit(r, r.choice(['i', 't']))
        col = [x for x in self.tables[tn]['cols'] if x[0] == c][0]
        if col[1] == 'ipk': return r.choice([str(r.randint(-60, 60)), 'null'])
        kind = 't' if col[1] == 'text' else self.kinds.get((tn, c), 'i')
        return lit(r, r.choice([kind, kind, kind, 'n']))

    def cond(self, c):
        r = self.r
        return r.choice(['%s = %s' % (c, lit(r)), '%s > %s' % (c, lit(r, 'i')), '%s is null' % c,
                         '%s like %s' % (c, r.choice(["'a%'", "'%b'", "'A_'"])), '%s in (%s, %s)' % (c, lit(r), lit(r)),
                         '%s between -10 and 10' % c, '%s < %s' % (c, lit(r, 't'))])

    def query(self, tn):
        r = self.r
        t = self.tables[tn]
        cs = [c[0] for c in t['cols']]
        c = r.choice(cs)
        return r.choice([
            'select %s from %s' % (', '.join(cs), tn),
            'select %s from %s where %s' % (', '.join(cs), tn, self.cond(c)),
            'select count(*), count(%s), min(%s), max(%s) from %s' % (c, c, c, tn),
            'select %s, count(*) from %s group by %s' % (c, tn, c),
            'select distinct %s from %s' % (c, tn),
            'select coalesce(%s, -999), %s from %s' % (c, c, tn),
            'select ev, v from lg',
        ])

def canon_py(v):
    if v is None: return 'N'
    if isinstance(v, bytes): return 'B' + v.hex()
    if isinstance(v, str): return 'T' + v
    if isinstance(v, int): return 'I%d' % v
    if float(v).is_integer() and abs(v) < 2**62: return 'I%d' % int(v)
    return 'R%.3f' % v

def ref_run(path, stmts):
    c = sqlite3.connect(path, isolation_level=None)
    res = []
    for s in stmts:
        if s.startswith('?'):
            try: res.append(('Q', sorted('\x1f'.join(canon_py(x) for x in row) for row in c.execute(s[1:]).fetchall())))
            except sqlite3.Error as e: res.append(('QERR', str(e)))
        else:
            try: c.execute(s); res.append(('S', 1, ''))
            except sqlite3.Error as e: res.append(('S', 0, str(e)))
    if c.in_transaction: c.execute('rollback')
    c.close()
    return res

def our_run(path, stmts, binary=BIN):
    p = subprocess.run([binary, 'y', path] + stmts, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    lines = p.stdout.split('\n')
    res, i = [], 0
    while i < len(lines):
        l = lines[i]
        if l.startswith('S '):
            parts = l.split(' ', 2); res.append(('S', int(parts[1]), parts[2] if len(parts) > 2 else ''))
        elif l.startswith('QERR'):
            res.append(('QERR', l[5:])); i += 1
            while i < len(lines) and lines[i] != 'QEND': i += 1
        elif l == 'QOK':
            rows = []; i += 1
            while lines[i] != 'QEND':
                rows.append(lines[i][2:].replace('\\x1f', '\x1f')); i += 1
            res.append(('Q', sorted(rows)))
        i += 1
    done = 'DONE' in lines
    return res, done, p.returncode, p.stdout[-400:] + p.stderr[-400:]

def norm_q(rows):
    out = []
    for row in rows:
        cells = []
        for c in row.split('\x1f'):
            if c.startswith('R'):
                try: c = 'R%.3f' % float(c[1:])
                except ValueError: pass
            cells.append(c)
        out.append('\x1f'.join(cells))
    return sorted(out)

def dump(path, tables):
    c = sqlite3.connect(path)
    out = {}
    for t in tables:
        cols = [r[1] for r in c.execute('pragma table_xinfo("%s")' % t)]
        out[t] = sorted(repr(tuple((type(x).__name__, x) for x in row)) for row in
                        c.execute('select %s from "%s"' % (', '.join('"%s"' % x for x in cols), t)))
    c.close()
    return out

def integrity(path):
    try:
        c = sqlite3.connect(path); r = c.execute('pragma integrity_check').fetchall(); c.close()
        return 'ok' if r == [('ok',)] else str(r[:4])
    except sqlite3.Error as e:
        return 'ERROR ' + str(e)

def rm(p):
    for s in ('', '-wal', '-shm', '-journal', '.building'):
        try: os.remove(p + s)
        except FileNotFoundError: pass

def run_seed(seed, variant):
    g = Gen(seed); g.make_schema()
    body = g.dml(g.r.randint(15, 45))
    A = os.path.join(WORK, 'ref_%d_%s.db' % (seed, variant)); B = os.path.join(WORK, 'our_%d_%s.db' % (seed, variant))
    rm(A); rm(B)
    if variant == 'ext':
        c = sqlite3.connect(B); c.executescript(';\n'.join(g.schema) + ';'); c.close()
        ours_stmts = body
    else:
        ours_stmts = g.schema + body
    ref = ref_run(A, g.schema + body)
    ref_cmp = ref[len(g.schema):] if variant == 'ext' else ref
    if variant == 'ext':
        bad = [x for x in ref[:len(g.schema)] if x[0] == 'S' and x[1] == 0]
        if bad: return ('skip', 'reference rejected schema: %s' % bad[0][2])
    try:
        got, done, rc, tail = our_run(B, ours_stmts)
    except subprocess.TimeoutExpired:
        return ('TIMEOUT', ours_stmts)
    if not done:
        return ('CRASH', 'rc=%d after %d results; tail=%r' % (rc, len(got), tail), ours_stmts[:len(got) + 1])
    for i, (x, y) in enumerate(zip(ref_cmp, got)):
        st = ours_stmts[i]
        if x[0] == 'S' and y[0] == 'S' and x[1] != y[1]:
            kind = 'UNSUPPORTED' if x[1] == 1 else 'ACCEPTS-INVALID'
            return (kind, st, 'sqlite3: %s | ours: %s' % (x[2] or 'ok', y[2] or 'ok'), ours_stmts[:i + 1])
        if x[0] != y[0]:
            return ('QSTATUS', st, repr(x)[:200], repr(y)[:200], ours_stmts[:i + 1])
        if x[0] == 'Q' and norm_q(x[1]) != norm_q(y[1]):
            return ('WRONG-RESULT', st, 'sqlite3: %r' % x[1][:8], 'ours: %r' % y[1][:8], ours_stmts[:i + 1])
    tabs = list(g.tables)
    ig = integrity(B)
    if ig != 'ok': return ('CORRUPT', ig, ours_stmts)
    da, db = dump(A, tabs), dump(B, tabs)
    for t in tabs:
        if da[t] != db[t]:
            return ('FILE-ROWS', t, 'ref: %s' % da[t][:6], 'ours: %s' % db[t][:6], ours_stmts)
    # reopen with our engine and dump every table
    qs = ['?select %s from "%s"' % (', '.join('"%s"' % c[0] for c in g.tables[t]['cols']), t) for t in tabs]
    got2, done2, rc2, tail2 = our_run(B, qs)
    if not done2: return ('REOPEN-CRASH', tail2)
    ref2 = ref_run(A, qs)
    for q, x, y in zip(qs, ref2, got2):
        if x[0] != y[0] or (x[0] == 'Q' and norm_q(x[1]) != norm_q(y[1])):
            return ('REOPEN-ROWS', q, repr(x)[:200], repr(y)[:200])
    # sqlite3 writes into our file, same in reference
    more = [s for s in g.dml(10) if not s.startswith('?')]
    r1 = ref_run(A, more); r2 = ref_run(B, more)
    if [x[1] for x in r1] != [x[1] for x in r2]: return ('INTEROP-STATUS', more, r1, r2)
    ig = integrity(B)
    if ig != 'ok': return ('INTEROP-CORRUPT', ig)
    if dump(A, tabs) != dump(B, tabs): return ('INTEROP-ROWS', more)
    # and our engine reads sqlite3's writes
    got3, done3, _, tail3 = our_run(B, qs)
    if not done3: return ('REREAD-CRASH', tail3)
    ref3 = ref_run(A, qs)
    for q, x, y in zip(qs, ref3, got3):
        if x[0] != y[0] or (x[0] == 'Q' and norm_q(x[1]) != norm_q(y[1])):
            return ('REREAD-ROWS', q, repr(x)[:200], repr(y)[:200])
    rm(A); rm(B)
    return ('ok',)

def main():
  summary = {}
  for seed in SEEDS:
      for variant in ('own', 'ext'):
          res = run_seed(seed, variant)
          summary.setdefault(res[0], []).append(seed)
          if res[0] != 'ok':
              print('SEED %d %s: %s' % (seed, variant, res[0]))
              for x in res[1:]:
                  if isinstance(x, list): print('   stmts(last 6):', x[-6:])
                  else: print('   ', str(x)[:600])
              sys.stdout.flush()
  print('SUMMARY', json.dumps({k: len(v) for k, v in summary.items()}))

if __name__ == '__main__':
    main()
