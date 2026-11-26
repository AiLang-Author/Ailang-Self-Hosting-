#!/usr/bin/env bash
# Run every sql_file_run mode with both compiler builds; check OK line + sqlite3 integrity.
ROOT=/home/bob/Ailang-Self-Hosting-/dev/conform/fuzz
W=/dev/shm/sfm; rm -rf "${W:?}"; mkdir -p "$W"
python3 -I "$ROOT/fixtures.py" "$W" >/dev/null
cp "$W/feat_strict.db" /tmp/feat_strict.db
cp "$W/feat_partial.db" /tmp/feat_partial.db
IC='import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);r=c.execute("pragma integrity_check").fetchall();print("ok" if r==[("ok",)] else r[:3])'
declare -A BIN
BIN[sfr]=/tmp/sql_file_run.x
BIN[sfr0]=/tmp/sql_file_run_scalar.x
for b in sfr sfr0; do
  for m in self gap ix schema ext mech feat; do
    db=$W/$b-$m.db
    rm -f "$db" "$db-wal" "$db-shm" "$db-journal"
    case $m in ext|mech|feat) cp "$W/$m.db" "$db";; esac
    out=$(timeout 300 "${BIN[$b]}" "$m" "$db" </dev/null 2>&1)
    rc=$?
    [ "$m" = self ] && db=/tmp/sqlfile_self.db
    printf '%s\n' "$out" > "$W/$b-$m.out"
    ic=$(python3 -c "$IC" "$db" 2>&1 | tail -1)
    echo "$b $m rc=$rc last=[$(printf '%s\n' "$out" | tail -1)] integrity=$ic"
  done
done
for m in self gap ix schema ext mech feat; do
  if cmp -s "$W/sfr-$m.out" "$W/sfr0-$m.out"; then
    echo "$m: both builds identical"
  else
    echo "$m: OUTPUT DIFFERS"
  fi
done
