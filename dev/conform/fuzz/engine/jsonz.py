# jsonz.py SFR seed [n]: JSON functions and the -> / ->> operators against
# sqlite3. Random documents (nested objects / arrays, escapes, unicode, big
# and small numbers, JSON5 forms, malformed text) meet random paths in every
# json_* scalar; each expression is evaluated by sqlite3 directly and by our
# engine (stored into a table, read back through sqlite3), comparing the
# storage class and the exact value, or that both raise an error. A second
# part runs json_group_array / json_group_object over a table.
import random, subprocess, sqlite3, sys, os, math
SFR = sys.argv[1]; seed = int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 400
R = random.Random(seed)
KEYS = ["a", "b", "c", "x y", "", "é", "a.b", "0", "[1]", "A", "aa", '"q"']
STRS = ["", "abc", "a\\\"b", "tab\\there", "\\u00e9t\\u00e9", "日本", "line\\nnext", "\\\\", "sl/ash", "\\/", "\\ud83d\\ude00", "12", "true", "null", " x "]
NUMS = ["0", "-0", "1", "-7", "3.5", "-0.25", "1e3", "1E-2", "2.5e+2", "9223372036854775807", "-9223372036854775808",
        "9223372036854775808", "123456789012345678901234567890", "1.0", "0.1", "1e400", "-1e400", "100"]
def jtext(d=0):
    r = R.random()
    if d > 3 or r < 0.45:
        k = R.random()
        if k < 0.35: return R.choice(NUMS)
        if k < 0.75: return '"%s"' % R.choice(STRS)
        return R.choice(["true", "false", "null"])
    if r < 0.72:
        return "[" + ", ".join(jtext(d + 1) for _ in range(R.randint(0, 4))) + "]"
    ks = R.sample(KEYS, R.randint(0, 4))
    if R.random() < 0.1 and ks: ks.append(ks[0])  # duplicate label
    return "{" + ",".join('"%s":%s' % (k.replace('"', '\\"'), jtext(d + 1)) for k in ks) + "}"
JSON5 = ["{a:1}", "[1,2,]", "{'a':'b'}", "0x1F", "+5", ".5", "5.", "Infinity", "-Infinity", "NaN", "[1 /*c*/,2]", "// c\n1", '"\\x41"', "{\"a\":1,}"]
BAD = ["", "[", "{", "[1,", "{\"a\"}", "{\"a\":}", "tru", "01", "\"abc", "[1]]", "{1:2}", "\"\\q\"", "  ", "[1] x", "\"\t\""]
def sq(s): return "'" + s.replace("'", "''") + "'"
def doc():
    r = R.random()
    if r < 0.75: return sq(jtext())
    if r < 0.85: return sq(R.choice(JSON5))
    if r < 0.93: return sq(R.choice(BAD))
    return R.choice(["null", "1", "2.5", "x'7b7d'", "'{}'", "'[]'"])
def path():
    if R.random() < 0.08: return R.choice(["'a'", "'$a'", "'$.'", "'$['", "'$[x]'", "null", "'$[-1]'", "'$.\"a'", "1"])
    p = "$"
    for _ in range(R.randint(0, 3)):
        k = R.random()
        if k < 0.45: p += "." + R.choice(["a", "b", "c", "aa", "A", "é", "0"])
        elif k < 0.55: p += '."%s"' % R.choice(["x y", "a.b", "", "[1]"])
        elif k < 0.85: p += "[%d]" % R.randint(0, 4)
        else: p += "[#-%d]" % R.randint(1, 3) if R.random() < 0.8 else "[#]"
    return sq(p)
def val():
    r = R.random()
    if r < 0.15: return "null"
    if r < 0.35: return R.choice(["1", "-2", "3.5", "0", "9223372036854775807", "1e300"])
    if r < 0.6: return sq(R.choice(["abc", "", "x\"y", "é", "12"]))
    if r < 0.85: return "json(%s)" % sq(jtext(2))
    return R.choice(["json_array(1, 2)", "json_object('k', 'v')", "x'00ff'", "'[1,2]'", "'{\"z\":1}'"])
def expr():
    f = R.choice(["json", "json_valid", "json_valid2", "json_type", "json_type2", "json_extract", "json_extract_n", "arrow", "arrow2", "arrowl",
                  "json_array", "json_object", "json_array_length", "json_array_length2", "json_insert", "json_replace", "json_set",
                  "json_remove", "json_patch", "json_quote", "json_error_position", "json_pretty", "jsonrt", "minify"])
    d = doc()
    if f == "json": return "json(%s)" % d
    if f == "minify": return "json(%s)" % sq(jtext().replace(",", " ,\n ").replace(":", " : "))
    if f == "json_valid": return "json_valid(%s)" % d
    if f == "json_valid2": return "json_valid(%s, %s)" % (d, R.choice(["1", "2", "3", "4", "6", "8", "0", "16"]))
    if f == "json_type": return "json_type(%s)" % d
    if f == "json_type2": return "json_type(%s, %s)" % (d, path())
    if f == "json_extract": return "json_extract(%s, %s)" % (d, path())
    if f == "json_extract_n": return "json_extract(%s)" % ", ".join([d] + [path() for _ in range(R.randint(2, 3))])
    if f == "arrow": return "%s -> %s" % (d, path())
    if f == "arrow2": return "%s ->> %s" % (d, path())
    if f == "arrowl": return "%s %s %s" % (d, R.choice(["->", "->>"]), R.choice(["'a'", "'b'", "0", "1", "-1", "'x y'", "2", "'$'"]))
    if f == "json_array": return "json_array(%s)" % ", ".join(val() for _ in range(R.randint(0, 4)))
    if f == "json_object":
        n = R.randint(0, 3); a = []
        for _ in range(n): a += [sq(R.choice(KEYS[:6])), val()]
        if R.random() < 0.05: a.append("1")  # odd count: error
        return "json_object(%s)" % ", ".join(a)
    if f == "json_array_length": return "json_array_length(%s)" % d
    if f == "json_array_length2": return "json_array_length(%s, %s)" % (d, path())
    if f in ("json_insert", "json_replace", "json_set"):
        a = [d]
        for _ in range(R.randint(1, 2)): a += [path(), val()]
        return "%s(%s)" % (f, ", ".join(a))
    if f == "json_remove": return "json_remove(%s)" % ", ".join([d] + [path() for _ in range(R.randint(0, 2))])
    if f == "json_patch": return "json_patch(%s, %s)" % (d, doc())
    if f == "json_quote": return "json_quote(%s)" % val()
    if f == "json_error_position": return "json_error_position(%s)" % d
    if f == "json_pretty": return "json_pretty(%s%s)" % (d, R.choice(["", "", ", '  '", ", ''", ", '\t'"]))
    return "json(jsonb(%s))" % d
exprs = [expr() for _ in range(N)]
c = sqlite3.connect(":memory:"); c.text_factory = bytes
want = []
for e in exprs:
    try: want.append(("ok", c.execute("select " + e).fetchone()[0]))
    except sqlite3.Error as ex: want.append(("err", str(ex)))
D = "/dev/shm/jsonz%d" % os.getpid(); os.makedirs(D, exist_ok=True)
db = D + "/f.db"
st = ["create table r(i int, v)"] + ["insert into r values (%d, %s)" % (i, e) for i, e in enumerate(exprs)]
open(D + "/st", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", db, D + "/st"], capture_output=True, text=True, timeout=600, errors="replace")
bad = 0
if p.returncode not in (0, 1): bad += 1; print("CRASH rc", p.returncode)
oks = [l for l in p.stdout.splitlines() if l.startswith("S ")]
cc = sqlite3.connect(db); cc.text_factory = bytes
got = dict(cc.execute("select i, v from r").fetchall()) if oks else {}
for i, e in enumerate(exprs):
    w = want[i]
    ok = oks[i + 1].startswith("S 1") if i + 1 < len(oks) else False
    if w[0] == "err":
        if ok:
            bad += 1
            if bad <= 25: print("SHOULD FAIL", e[:160], "| sqlite:", w[1][:80], "| ours:", repr(got.get(i))[:100])
        continue
    if not ok:
        bad += 1
        if bad <= 25: print("FAILED", e[:160], "| sqlite:", repr(w[1])[:120], "|", oks[i + 1][:80] if i + 1 < len(oks) else "?")
        continue
    a, b = got.get(i), w[1]
    same = type(a) == type(b) and (a == b or (isinstance(a, float) and math.isnan(a) and math.isnan(b)))
    if not same:
        bad += 1
        if bad <= 25: print("DIFF", e[:160], "| ours:", repr(a)[:150], "| sqlite:", repr(b)[:150])
cc.close()
# aggregates: json_group_array / json_group_object over a grouped table
rows = [(R.randrange(4), R.choice(["k1", "k2", "é", None, "k1"]), R.choice([1, 2.5, "s", None, '{"a":1}', "x\"y"])) for _ in range(R.randint(0, 25))]
st = ["create table g(k, l, v)"] + ["insert into g values (%s)" % ", ".join("null" if x is None else (sq(x) if isinstance(x, str) else repr(x)) for x in r) for r in rows]
aq = ["json_group_array(v)", "json_group_object(l, v)", "json_group_array(json_quote(v))", "json_group_array(distinct v)",
      "json_group_object(coalesce(l, 'n'), json_quote(v))", "count(*)"]
st.append("create table out(i, k, v)")
for i, a in enumerate(aq):
    st.append("insert into out select %d, k, %s from (select * from g order by rowid) group by k" % (i, a))
s0 = sqlite3.connect(":memory:"); s0.text_factory = bytes
for s in st:
    try: s0.execute(s)
    except sqlite3.Error as ex: print("REFERR", s[:80], ex)
os.unlink(db)
open(D + "/st", "w").write("\0".join(st) + "\0")
p = subprocess.run([SFR, "z", db, D + "/st"], capture_output=True, text=True, timeout=600, errors="replace")
if p.returncode not in (0, 1): bad += 1; print("CRASH agg rc", p.returncode)
cc = sqlite3.connect(db); cc.text_factory = bytes
try: x = cc.execute("select * from out order by i, k").fetchall()
except sqlite3.Error as ex: x = str(ex)
y = s0.execute("select * from out order by i, k").fetchall()
if x != y:
    bad += 1; print("AGG differ", [a for a in x if a not in y][:4] if isinstance(x, list) else x, [a for a in y if a not in (x if isinstance(x, list) else [])][:4])
import shutil; shutil.rmtree(D)
print("SEED", seed, "exprs", N, "bad", bad)
