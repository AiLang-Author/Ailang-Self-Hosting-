# Differential test of scalar built-ins: each expression is evaluated by
# sqlite3 directly and by our engine (stored into a table, read back through
# sqlite3), comparing storage class and exact value.
import random, subprocess, sqlite3, sys, os, math
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 500
R = random.Random(seed)
TXT = ["'abc'", "'ABC'", "''", "' x y '", "'héllo wörld'", "'日本語テキスト'", "'a''b'", "'12'", "' 12 '", "'1.5e3'", "'-7'", "'0x1F'", "'abcabc'", "'%'", "'xyz  '", "'  '", "'é'", "'💡ok'"]
def num():
    return R.choice([str(R.randint(-100, 100)), str(R.randint(-10**18, 10**18)), repr(R.uniform(-1e4, 1e4)),
                     R.choice(["0", "-0.0", "1e308", "-1e308", "1e-310", "0.5", "-0.5", "2.5", "1.005", "2.675", "1e15", "123456789.987654321", "9223372036854775807", "-9223372036854775808", "0.1", "100", "-3"])])
def arg():
    k = R.random()
    if k < 0.08: return "null"
    if k < 0.45: return num()
    if k < 0.85: return R.choice(TXT)
    return "x'%s'" % os.urandom(R.choice([0, 1, 3, 6])).hex()
FMTS = ["'%d'", "'%5d|%-5d|%05d'", "'%x %X %o'", "'%#x %#o'", "'%,d'", "'%+d % d'", "'%.3f'", "'%10.2f|%-10.2f|%010.2f'", "'%e'", "'%.2E'", "'%g'", "'%.3g'",
        "'%#g'", "'%!.20f'", "'%!.15g'", "'%s|%10s|%-10s|%.2s'", "'%q'", "'%Q'", "'%w'", "'%c'", "'%5c'", "'%%'", "'%!.3s'", "'%.0f'", "'%,.2f'", "'%i'", "'%u'", "'%z'", "'%*d'", "'%.*f'", "'%r'", "'%n'", "'abc'", "'%'", "'%5.1e'"]
def expr():
    f = R.choice(["length", "octet_length", "upper", "lower", "typeof", "trim", "ltrim", "rtrim", "trim2", "ltrim2", "rtrim2", "hex", "unhex", "quote", "round", "round2",
                  "unicode", "zeroblob", "sign", "substr2", "substr3", "instr", "replace", "printf", "printf", "printf", "char", "concat", "concat_ws", "min", "max",
                  "iif", "ifnull", "abs", "ceil", "floor", "trunc", "sqrt", "ln", "log", "log2", "log10", "exp", "pow", "mod", "likely", "nullif", "coalesce"])
    if f in ("trim2", "ltrim2", "rtrim2"): return "%s(%s, %s)" % (f[:-1], arg(), R.choice(["' '", "'ab'", "'é'", "'x '", "null", "''"]))
    if f == "round2": return "round(%s, %s)" % (arg(), R.choice(["0", "1", "2", "3", "5", "-1", "null", "'2'", "40"]))
    if f == "substr2": return "substr(%s, %s)" % (arg(), R.choice(["0", "1", "2", "-1", "-3", "5", "null", "100", "-100"]))
    if f == "substr3": return "substr(%s, %s, %s)" % (arg(), R.choice(["0", "1", "2", "-1", "-3", "5"]), R.choice(["0", "1", "2", "-1", "-2", "3", "null", "100"]))
    if f in ("instr", "pow", "mod", "nullif", "ifnull", "log"): return "%s(%s, %s)" % (f, arg(), arg())
    if f == "replace": return "replace(%s, %s, %s)" % (arg(), R.choice(["'a'", "'b'", "''", "'é'", "'abc'", "null", "1"]), R.choice(["'X'", "''", "'ZZ'", "null", "2"]))
    if f == "printf": return "printf(%s)" % ", ".join([R.choice(FMTS)] + [arg() for _ in range(R.randint(0, 3))])
    if f in ("char", "concat", "min", "max", "coalesce"): return "%s(%s)" % (f, ", ".join(arg() for _ in range(R.randint(2, 4))))
    if f == "concat_ws": return "concat_ws(%s)" % ", ".join([R.choice(["','", "''", "null", "' - '"])] + [arg() for _ in range(R.randint(1, 3))])
    if f == "iif": return "iif(%s, %s, %s)" % (arg(), arg(), arg())
    if f == "unhex": return "unhex(%s)" % R.choice(["'0aFF'", "'0a ff'", "'abc'", "'zz'", "''", "null", "'12-34'"])
    return "%s(%s)" % (f, arg())
exprs = [expr() for _ in range(N)]
c = sqlite3.connect(":memory:"); c.text_factory = bytes
want = []
for e in exprs:
    try: want.append(("ok", c.execute("select " + e).fetchone()[0]))
    except sqlite3.Error as ex: want.append(("err", str(ex)))
D = "/dev/shm/fnz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/f.db"
for suf in ("", "-journal"):
    try: os.unlink(db + suf)
    except FileNotFoundError: pass
st = ["create table r(i int, v)"] + ["insert into r values (%d, %s)" % (i, e) for i, e in enumerate(exprs)]
open(D + "/st", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", db, D + "/st"], capture_output=True, text=True, timeout=600)
oks = [l for l in p.stdout.splitlines() if l.startswith("S ")]
cc = sqlite3.connect(db); cc.text_factory = bytes
got = dict(cc.execute("select i, v from r").fetchall())
bad = 0
TRANS = ("sqrt", "ln(", "log", "exp", "pow")
for i, e in enumerate(exprs):
    w = want[i]
    ok = oks[i + 1].startswith("S 1") if i + 1 < len(oks) else False
    if w[0] == "err":
        if ok: bad += 1; print("SHOULD FAIL", e[:150], "| sqlite:", w[1][:100], "| ours:", repr(got.get(i))[:100])
        continue
    if not ok:
        bad += 1; print("FAILED", e[:150], "| sqlite:", repr(w[1])[:150], "|", oks[i + 1][:100] if i + 1 < len(oks) else "?"); continue
    a, b = got.get(i), w[1]
    if isinstance(b, bytes) and len(b) > 1000000: continue
    same = type(a) == type(b) and (a == b or (isinstance(a, float) and math.isnan(a) and math.isnan(b)))
    if not same and isinstance(a, float) and isinstance(b, float) and any(t in e for t in TRANS) and abs(a - b) <= 4e-16 * max(abs(a), abs(b)):
        same = True
    if not same:
        bad += 1
        if bad <= 25: print("DIFF", e[:150], "| ours:", repr(a)[:150], "| sqlite:", repr(b)[:150])
print("SEED", seed, "exprs", N, "bad", bad)
