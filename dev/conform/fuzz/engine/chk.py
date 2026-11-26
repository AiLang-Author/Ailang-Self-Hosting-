import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
for q in sys.argv[2:] or ["pragma integrity_check"]:
    try:
        print(q, "->", c.execute(q).fetchall())
    except Exception as e:
        print(q, "-> ERR", e)
