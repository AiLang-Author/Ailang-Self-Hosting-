#!/usr/bin/env python3
"""minimize.py BIN SEED [variant]: shrink a failing fuzz seed to a minimal statement list
that still fails with the same kind of divergence."""
import os, sys
os.environ['FZBIN'] = sys.argv[1]
os.environ.setdefault('FZWORK', '/dev/shm/fzm')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuzz
os.makedirs(fuzz.WORK, exist_ok=True)

def check(stmts):
    """Return failure kind for running stmts (all through both engines) or 'ok'."""
    A = os.path.join(fuzz.WORK, 'mA.db'); B = os.path.join(fuzz.WORK, 'mB.db')
    fuzz.rm(A); fuzz.rm(B)
    ref = fuzz.ref_run(A, stmts)
    try:
        got, done, rc, tail = fuzz.our_run(B, stmts)
    except Exception:
        return 'TIMEOUT'
    if not done: return 'CRASH'
    for x, y in zip(ref, got):
        if x[0] == 'S' and y[0] == 'S' and x[1] != y[1]:
            return 'UNSUPPORTED' if x[1] == 1 else 'ACCEPTS-INVALID'
        if x[0] != y[0]: return 'QSTATUS'
        if x[0] == 'Q' and fuzz.norm_q(x[1]) != fuzz.norm_q(y[1]): return 'WRONG-RESULT'
    ig = fuzz.integrity(B)
    if ig != 'ok': return 'CORRUPT'
    tabs = []
    import sqlite3
    try:
        c = sqlite3.connect(A); tabs = [r[0] for r in c.execute("select name from sqlite_schema where type='table'")]; c.close()
        if fuzz.dump(A, tabs) != fuzz.dump(B, tabs): return 'FILE-ROWS'
    except sqlite3.Error:
        return 'CORRUPT'
    return 'ok'

seed = int(sys.argv[2])
g = fuzz.Gen(seed); g.make_schema(); body = g.dml(g.r.randint(15, 45))
stmts = g.schema + body
kind = check(stmts)
print('seed', seed, 'kind', kind, 'len', len(stmts))
if kind == 'ok': sys.exit(0)
# truncate after the first divergence point by trying prefixes
lo = 1
while lo < len(stmts) and check(stmts[:lo]) != kind: lo += 1
stmts = stmts[:lo]
changed = True
while changed:
    changed = False
    i = 0
    while i < len(stmts):
        t = stmts[:i] + stmts[i + 1:]
        if t and check(t) == kind:
            stmts = t; changed = True
        else:
            i += 1
print('MIN', kind)
for s in stmts: print('  ', s)
