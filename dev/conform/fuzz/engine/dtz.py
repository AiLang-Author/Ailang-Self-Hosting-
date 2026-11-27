# Differential test of the date/time functions: each expression is evaluated
# by sqlite3 directly and by our engine (stored into a table, read back
# through sqlite3), comparing storage class and exact value. 'now' differs
# between the two processes, so expressions using it are compared through
# shape-only wrappers (see NOWS).
# usage: dtz.py SFR seed [N]     (TZ in the environment applies to both)
import random, subprocess, sqlite3, sys, os, math
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 500
R = random.Random(seed)

def d2(a, b): return "%02d" % R.randint(a, b)
def ymd():
    y = R.choice(["%04d" % R.randint(0, 9999), "%04d" % R.randint(1900, 2100), "%04d" % R.randint(1965, 2040), "-%04d" % R.randint(0, 4713), "1970", "2000", "2024", "9999", "0000"])
    return "%s-%s-%s" % (y, d2(0, 13), d2(0, 32)) if R.random() < 0.1 else "%s-%s-%s" % (y, d2(1, 12), d2(1, 31))
def hms():
    k = R.random()
    base = "%s:%s" % (d2(0, 24), d2(0, 59))
    if k < 0.3: return base
    s = base + ":" + d2(0, 59)
    if k < 0.6: return s
    return s + "." + "".join(R.choice("0123456789") for _ in range(R.randint(1, 9)))
def tz():
    return R.choice(["", "", "", "Z", "z", "+00:00", "-05:00", "+05:30", " +14:00", "-12:00", "+15:00", "+01:60", " ", "x"])
def tstr():
    k = R.random()
    if k < 0.45: s = ymd() + R.choice([" ", "T", "  ", "t", ""]) + hms() + tz()
    elif k < 0.6: s = ymd()
    elif k < 0.7: s = hms() + tz()
    elif k < 0.8: s = R.choice(["2024-02-30", "2023-02-29", "2024-02-29", "2024-04-31", "2024-12-31 23:59:59.9995", "2024-01-01 24:00", "24:00:00", "1970-01-01", "2038-01-19 03:14:08", "2007-03-11 02:30", "2007-11-04 01:30", "2024-03-10 02:30:00", "2024-11-03 01:30:00", "1969-12-31 23:59:59", "-4713-11-24 12:00:00", "-4713-11-24 11:59:59", "9999-12-31 23:59:59.999"])
    else: s = R.choice(["now", "NOW", "subsec", "x", "", "2024", "2024-1-1", " 2024-01-01", "2024-01-01 ", "2024-01-01 10", "12:3"])
    if s.lower() in ("now", "subsec"): NOW[0] = 1
    return "'%s'" % s
def num():
    return R.choice([str(R.randint(0, 5373484)), "%.6f" % R.uniform(0, 5373485), str(R.randint(-210866760000, 253402300799)), str(R.randint(0, 2000000000)),
                     "%.3f" % R.uniform(0, 2e9), "'%d'" % R.randint(0, 3000000), "2460000.5", "0", "-1", "5373484.5", "1e10", "-0.0", "1700000000", "1700000000.5", "253402300799", "'2460000.25'", "null"])
def mod():
    k = R.random()
    if k < 0.35:
        u = R.choice(["day", "days", "hour", "hours", "minute", "minutes", "second", "seconds", "month", "months", "year", "years", "DAYS", "Month", "secs", "dayz"])
        n = R.choice([str(R.randint(-100, 100)), "%.3f" % R.uniform(-1000, 1000), str(R.randint(-20000, 20000)), "+" + str(R.randint(0, 50)), "1.5", "-0.5", "0", "1e3", "-14713", "14712", "176545", "5373484"])
        return "'%s%s%s'" % (n, R.choice([" ", "  ", ""]), u)
    if k < 0.5: return "'%s'" % R.choice(["start of month", "start of year", "start of day", "START OF MONTH", "start of week", "start of  day"])
    if k < 0.6: return "'weekday %s'" % R.choice(["0", "1", "2", "3", "4", "5", "6", "7", "-1", "6.0", "1.5", "+2", " 3"])
    if k < 0.75: return "'%s'" % R.choice(["unixepoch", "julianday", "auto", "localtime", "utc", "subsec", "subsecond", "ceiling", "floor", "Localtime", "UTC", "end of month", "bogus"])
    if k < 0.9:
        sg = R.choice(["+", "-", ""])
        return "'%s%04d-%02d-%02d%s'" % (sg, R.randint(0, 30), R.randint(0, 12), R.randint(0, 31), R.choice(["", " %s" % hms(), " 25:00"]))
    sg = R.choice(["+", "-", ""])
    return "'%s%s'" % (sg, hms())
def dateargs():
    a = [R.choice([tstr, tstr, num])()] + [mod() for _ in range(R.choice([0, 0, 1, 1, 2, 3, 4]))]
    return ", ".join(a)
FMT = ["%d", "%e", "%f", "%F", "%G", "%g", "%H", "%k", "%I", "%l", "%j", "%J", "%m", "%M", "%p", "%P", "%R", "%s", "%S", "%T", "%u", "%w", "%U", "%V", "%W", "%Y", "%%", "x", " ", "%Q", "%"]
def expr():
    f = R.choice(["date", "time", "datetime", "julianday", "unixepoch", "strftime", "strftime", "timediff"])
    if f == "strftime":
        fm = "".join(R.choice(FMT) for _ in range(R.randint(1, 6)))
        if R.random() < 0.1: fm = "".join(FMT[:27])
        return "strftime('%s', %s)" % (fm.replace("'", "''"), dateargs())
    if f == "timediff": return "timediff(%s, %s)" % (R.choice([tstr, num])(), R.choice([tstr, num])())
    return "%s(%s)" % (f, dateargs())
# 'now' differs between processes: compare only the shape of such results.
NOW = [0]
def gen():
    NOW[0] = 0
    e = expr()
    if NOW[0]: return "typeof(%s)" % e
    return e
exprs = [gen() for _ in range(N)]
exprs += ["typeof(current_date) || length(current_date)", "typeof(current_time) || length(current_time)", "typeof(current_timestamp) || length(current_timestamp)",
          "current_date = date('now')", "current_timestamp = datetime('now')", "datetime('now') = datetime('now')", "julianday('now') - julianday(current_timestamp) < 0.0001"]
c = sqlite3.connect(":memory:"); c.text_factory = bytes
want = []
for e in exprs:
    try: want.append(("ok", c.execute("select " + e).fetchone()[0]))
    except sqlite3.Error as ex: want.append(("err", str(ex)))
D = "/dev/shm/dtz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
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
for i, e in enumerate(exprs):
    w = want[i]
    ok = oks[i + 1].startswith("S 1") if i + 1 < len(oks) else False
    if w[0] == "err":
        if ok: bad += 1; print("SHOULD FAIL", e[:200], "| sqlite:", w[1][:100], "| ours:", repr(got.get(i))[:100])
        continue
    if not ok:
        bad += 1; print("FAILED", e[:200], "| sqlite:", repr(w[1])[:150], "|", oks[i + 1][:100] if i + 1 < len(oks) else "?"); continue
    a, b = got.get(i), w[1]
    same = type(a) == type(b) and a == b
    if not same:
        bad += 1
        if bad <= 30: print("DIFF", e[:200], "| ours:", repr(a)[:120], "| sqlite:", repr(b)[:120])
for suf in ("", "-journal"):
    try: os.unlink(db + suf)
    except FileNotFoundError: pass
os.unlink(D + "/st"); os.rmdir(D)
print("SEED", seed, "exprs", len(exprs), "bad", bad)
