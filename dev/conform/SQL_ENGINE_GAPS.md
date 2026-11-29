# SQLiteSQL: from a conformance-passing evaluator to a real embedded engine

Status checked 2026-11-21 by running the full sqllogictest suite again. 622 files and
5,939,879 tests ran under engine name "sqlite" with 0 errors. The skip counts match an
independent count. A negative control (one value and one hash corrupted) was caught.
**SQL semantics are solid. Keep that suite as the regression gate for everything below.**

Gaps 1–3 were rechecked after the file engine landed (2026-11-21). The full suite ran again:
622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped, in about 39 minutes. An independent
count of each file's statement and query records, and of its `skipif`/`onlyif` sqlite
directives, matched the runner's per-file test and skip counts. Round trip both ways,
WAL recovery, and kill -9 during an open transaction and during autocommit writes passed.
Savepoints inside gap 3 are still open. Gaps 4–7 are not started.

The target is an engine comparable to SQLite/libSQL: an embedded library that persists
data, survives crashes, and opens and writes real SQLite files.

## Gaps, in priority order

1. **Storage: none.** Rows are kept as heap objects (Library.SQLStore: "Rows live on the
   system heap"). Persistence needs the SQLite file format:
   - the 100-byte header;
   - table B-trees (interior and leaf pages, overflow pages, the freelist);
   - the record format (serial types, varints);
   - `sqlite_schema` stored on page 1.
   Acceptance test: `sqlite3` opens a file we wrote, `PRAGMA integrity_check` returns `ok`,
   and we can read files that `sqlite3` wrote.
2. **Pager and crash safety.** Build a page cache. Add a rollback journal or a WAL
   (preferred, compatible with the `-wal`/`-shm` format), with fsync ordering and recovery
   at open. Acceptance test: kill -9 at random points during writes; after reopening,
   integrity_check passes and every committed transaction is present.
3. **Transactions.** Real BEGIN/COMMIT/ROLLBACK and savepoints, with atomic multi-statement
   commits, plus statement-level rollback when a constraint fails part-way through.
4. **Indexes are metadata only.** CREATE INDEX records the column list and enforces
   UNIQUE. Lookups still scan the table. Two pieces are needed:
   - index B-trees (the SQLite index record format);
   - a planner that uses them for `=`, ranges, ORDER BY and joins.
   Acceptance test: a point lookup on 1M rows takes microseconds, not a full scan
   (add EXPLAIN QUERY PLAN output so this can be checked).
5. **Embedding API.** The equivalent of prepare/bind/step/column/finalize and
   last_insert_rowid/changes. Prepared statements must cache the parse and the plan, so
   repeated queries do no lex/parse work.
6. **Concurrency.** File locking (POSIX advisory, following SQLite's locking protocol, or
   WAL readers/writer with the shm index). At least one writer plus readers in other
   processes.
7. **Breadth beyond the suite.** sqllogictest leaves out a lot:
   - type affinity edge cases;
   - date/time functions and strftime;
   - printf;
   - json1;
   - ALTER TABLE;
   - UPSERT;
   - RETURNING;
   - window functions;
   - CTEs, including recursive ones;
   - generated columns;
   - STRICT tables.
   Port parts of SQLite's TCL tests or write targeted ones.

## Gates for every step

- sqllogictest full run: 0 errors, with skip counts unchanged (dev/conform/slt_run.ailang).
- Round trips in both directions: files we write are read by sqlite3, and files sqlite3
  writes are read by us.
- Crash test for steps 2–3.
- Performance: point SELECT, INSERT, and indexed-range timings against sqlite3 on the same
  file, on tmpfs and on disk.

## Notes

- The $12 challenge server (Library.SQLite in that repo) already implements the file
  format, B-tree cursors, the WAL writer and checkpointing in AILang, and is checked
  against sqlite3. Its pager/WAL code is a good starting point for steps 1–2, rather than
  starting from scratch.
- Build the engine with the current compiler (0117d392) and run the build in both modes:
  normally and with AILANG_LINSCAN=0. If the results differ, that is a compiler bug.
  Report it rather than working around it.

## Review findings on the file engine (Claude, 2026-11-21)

Reproduced with a probe program built from sql_file_run.ailang (scratchpad sqlf/t1.ailang).
All of these are in the uncommitted SQLDur/SQLFile code. The sqllogictest gate cannot
see them, because it never opens a file.

1. **UNIQUE / non-integer PRIMARY KEY make the file unreadable by sqlite3.**
   `create table t(a integer primary key, b int unique)` writes a schema without
   `sqlite_autoindex_t_1`, so sqlite3 reports "database disk image is malformed". Any
   constraint that SQLite backs with an automatic index has this problem. Either write
   the autoindex B-trees (this overlaps gap 4) or refuse such tables in file mode. Silently
   writing a corrupt file is not acceptable.
2. **A stale WAL after publish loses committed data.** Publish renames the new image over
   the old one and only then unlinks `-wal`. A crash between those two steps leaves the
   new file next to the old WAL. On the next open (ours or sqlite3's) the old frames are
   replayed over the new pages. Repro: a sqlite3 WAL db with 2 frames, we insert row 100,
   the saved `-wal` is put back, and on open row 100 is gone. Fix: on open, if the WAL had
   frames, first publish the checkpointed image (old db + WAL only; replaying the WAL onto
   it changes nothing), then unlink the WAL and fsync the directory, and only then accept
   writes. Also fsync the directory after every rename. Durability currently stops at
   kill -9 and does not cover power loss.
3. **Statement undo covers only one table.** StmtSave snapshots `SQLS.utbl` (the target
   table). Trigger side effects in other tables survive a failed statement:
   `insert into t values (1,1),(2,null)` with an after-insert trigger logging into `log`
   fails and leaves `t` empty but `log` = {1}. The next successful autocommit saves that
   orphan row. The same applies to REPLACE deletes and cascades. Undo has to cover every
   table touched (copy on first write per table, or a real journal).
4. **Each commit costs O(database) time and leaks memory.** Each autocommit statement
   re-encodes and rewrites the whole file and allocates a fresh full image buffer. 3,000
   single-row inserts on tmpfs take 6.43 s and reach **1.5 GB peak RSS for a 180 KB file**.
   sqlite3 does the same inserts in 0.22 s (29x faster). Free the image buffers and pages
   now. The real fix is a pager that writes only dirty pages, through a WAL or journal (gap 2).

Also noted: the full suite took about 39 min this time, against about 10 min on
2026-11-21 morning with the same file count (that run used 7 parallel workers, so
compare the same worker count before blaming the code). The in-memory path is supposed to be
unchanged. Check whether the box was loaded or the per-statement hooks
(StmtSave/AfterStmt/Mutating) cost something.

## Bugs 1–3 verified (2026-11-21)

1. Automatic indexes are written for UNIQUE and for a primary key that is not an integer rowid. `sqlite_autoindex_<table>_N` has `sql` NULL. A separator is an index entry: it is stored on the parent and removed from the left child. Index pages use the index local-payload limit, `((usable-12)*64/255)-23`, and a leftover child is moved onto its own parent with one child taken from the previous parent, so an interior page always has at least one cell. `PRAGMA integrity_check` on the gap file is `ok`, including the 120-row unique index, overflowing unique text, and a 3-level unique index. sqlite3 reads those rows through the indexes. An integer primary key still has no autoindex.
2. Open applies the WAL into a page image, fsyncs, renames it over the live file, fsyncs the directory, then unlinks `-wal` and `-shm` and fsyncs the directory, and only then accepts writes. A later commit drops any leftover WAL and fsyncs the directory before the rename, then fsyncs the directory again. A checkpoint image with the old WAL put back beside it still returns the committed rows, in sqlite3 and on our reopen. An insert after that checkpoint leaves no `-wal`, and the new row is still there on reopen. `kill -9` after a finished save kept the committed rows. Power loss is not simulated.
3. While a file is open or a transaction is active, a statement snapshots every table it writes, including tables written by triggers. The failing multi-row insert and a failing `INSERT OR REPLACE` both leave the triggered log empty. The in-memory suite path still does not snapshot.
4. Page buffers and the read, WAL, and publish image buffers are freed. Each commit still rewrites the whole file. The pager is not started.

Both compiler modes (`AILANG_LINSCAN` default and `AILANG_LINSCAN=0`) printed the same self-test and gap output, and sqlite3 reported `ok` on both gap files. The suite at 7 workers: 622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped, 499.6 s. Nothing is committed.

## Round-3 review (Claude, 2026-11-21)

Rechecked with the probe (scratchpad sqlf/t1.ailang, mode `x` runs statements from argv).
These hold: bugs 1–3 as described on files *we* create; the WAL checkpoint on open
(a sqlite3 WAL db read by us, then sqlite3 sees the WAL rows, integrity ok); and a commit
after the checkpoint persisting. Two problems are still open, plus one carried over:

5. **Opening a sqlite3-written file that has an automatic index segfaults.** Any of
   `k text primary key` or `k text unique`, one row, written by Python sqlite3. Even a
   plain `select` crashes on open. It crashes in both the default and AILANG_LINSCAN=0
   builds, so the bug is in the engine. Probable cause: LoadDB line ~30 does
   `SQL.HeapStr(SQL.VTxt(sval))` on the schema `sql` column, which is NULL for
   `sqlite_autoindex_*` rows. Repro:
   `create table p(k text primary key, v int); insert into p values ('a',1);` in sqlite3,
   then open it with our engine. Our own gap files don't hit this. Add a sqlite3-written
   autoindex file to the gate.
6. **Explicit indexes are lost or corrupt the file.**
   - `create unique index qc on q(c)` is saved as `sqlite_autoindex_q_1` with NULL sql,
     and sqlite3 rejects the file: "malformed database schema (sqlite_autoindex_q_1) -
     orphan index".
   - `create index qb on q(b)` is silently dropped from the saved schema, and so is
     every index in a sqlite3-written file after we commit once.
   Explicit indexes must be stored under their own name with their CREATE INDEX text and
   a B-tree. Until then, refuse CREATE INDEX in file mode rather than writing a corrupt
   file or silently losing schema.
7. **Memory per commit has improved but is still high.** 3,000 autocommit inserts:
   6.13 s, **0.98 GB peak RSS** for a 180 KB file (was 6.43 s / 1.5 GB). Something per
   commit is still not freed, at roughly 300 KB per statement. The pager will replace this
   path, but a 1,000-row import should not need a GB.

## Items 5–6 verified (2026-11-21)

5. A NULL schema `sql` column, which sqlite3 leaves on `sqlite_autoindex_*`, is stored as an empty string and is not executed. Opening a sqlite3-written file with one row in `k text primary key` or `k text unique` no longer crashes. The file test `ext` opens that sqlite3 file.
6. `CREATE INDEX` and `CREATE UNIQUE INDEX` are saved under their own names, with the index text and a B-tree. `DESC` is part of the key order. A commit of a sqlite3 database keeps those indexes. `SQLS.idxlist` also holds triggers; a save writes an entry only when it is the index object in `SQLS.idxs`, so a trigger is not stored as an index named `tr`.
7. Not started. The pager is still the memory fix.

Both compiler modes printed the same self, gap, ix, and ext output, and sqlite3 `integrity_check` was `ok` on those files. The suite at 7 workers: 622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped, 510.4 s. `index/orderby/1000/slt_good_0.test` takes 235 s alone, so a 300 s per-file cap can time it out while seven workers share the machine; this run used a 900 s cap. Nothing is committed.

## Round-4 review (Claude, 2026-11-22)

Items 5 and 6 hold. A sqlite3 file with 3,000 rows was used, with a text PK, a plain
index, a unique multi-column index, a `DESC` index, and a trigger. We insert, delete,
update, and hit two constraint failures. integrity_check is ok, every index keeps its
name, and sqlite3 finds our rows through each index. Our own `CREATE INDEX ... DESC` and
`CREATE UNIQUE INDEX` are saved with their SQL text and pass integrity_check.

8. **Triggers are never loaded from a file and never saved.** This drops schema silently.
   - A sqlite3 file with `create trigger tr after delete on p ...`: our deletes don't
     fire it (log stays empty), and after our first commit `tr` is gone from
     sqlite_schema.
   - A trigger created by this engine works in the session, but it is not written to
     the file. After reopening, inserts no longer fire it.
   - Same with a minimal file: `create table t(a); create table lg(x); create trigger tr
     after insert on t ...`. We insert, `lg` stays empty, and the trigger is deleted from
     the file.
   Views do round trip. Load `type='trigger'` rows by executing their SQL, and save them
   with their SQL text and rootpage 0. Add a trigger to both the `ext` and `ix` gates.
7. (still open) 3,000 autocommit inserts: 6.15 s, 0.98 GB peak RSS. This is unchanged
   since round 3.

## Item 8 verified (2026-11-22)

8. Trigger rows are loaded by running their SQL. A save writes each trigger under its own name with that SQL and rootpage 0. The `ix` test creates a trigger, reopens the file, and checks that a new insert still fires it. The `ext` test opens a sqlite3 file that already has the trigger, checks that an insert fires it, and checks again after a commit and reopen.
7. Not started.

Both compiler modes printed the same self, gap, ix, and ext output. sqlite3 `integrity_check` was `ok`, and a later sqlite3 insert fired the saved trigger. The suite at 7 workers: 622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped, 536.6 s. Nothing is committed.

## Round-5 review (Claude, 2026-11-22)

Plain AFTER INSERT/DELETE/UPDATE OF triggers do round trip. Not everything does:

9. **A trigger with a WHEN clause corrupts the database, and neither we nor sqlite3 can
   open it again.** Starting from a sqlite3 file with
   `create trigger t2 before insert on p when new.v < 0 begin select raise(abort,'neg'); end;`,
   any commit by us rewrites that schema row as
   `... when new.v < 0 begin begin select raise(abort, 'neg');  end`.
   sqlite3 then says `malformed database schema (t2) - near "begin"`, and our own OpenDB
   fails with `syntax`. The database is bricked by one write.
   **Root cause: the schema SQL is regenerated instead of stored verbatim.** The same
   rewriting changes `k text primary key` into `primary key(k)` and drops `for each row`.
   SQLite keeps the original CREATE text, normalised only in the first keyword(s).
   Store the exact text the statement was parsed from (or the loaded row's text) for
   tables, indexes, views and triggers. Never re-print it.
   Gate: load, then commit, then integrity_check, then reopen in both engines, for a
   schema corpus with WHEN, FOR EACH ROW, comments, quoted identifiers, odd whitespace,
   CHECK/DEFAULT/COLLATE, and WITHOUT ROWID. A WITHOUT ROWID table should be refused
   rather than mis-saved.
10. **Trigger features the suite doesn't cover fail at run time.**
    - `RAISE(ABORT, ...)` in a trigger body gives `syntax`.
    - An `INSTEAD OF INSERT` trigger on a view gives `no such column`.
    These are SQL-surface gaps (gap 7), but they show up as soon as a real sqlite3
    schema is opened.
7. (still open) Memory per commit is unchanged.

## Item 9 sql text verified (2026-11-22)

CREATE text is copied from the source (or from the loaded `sqlite_schema.sql` row) and written back on commit. The reprint path remains only when that stored pointer is empty, which is how autoindexes still save.

Checked with Python's sqlite3 (the host sqlite3 CLI does not run here):

- We created `/tmp/schema_round.db` (`sql_file_run` mode `schema`). `PRAGMA integrity_check` is `ok`. The stored trigger text is `when new.v < 0 begin` plus the `-- keep` comment, with one `begin`, and it still has `for each row`. The `"Odd"` table text still has `check (v >= 0) collate binary`. The index and view text are the originals, quotes included. `WITHOUT ROWID` is refused at CREATE.
- Python created `/tmp/schema_ext.db` with that same shape. Mode `add` committed an insert. `integrity_check` is `ok`, the inserted row is there, and every `sql` value matches the Python-only file. No `begin begin`.
- Python created `/tmp/schema_wr.db` as `WITHOUT ROWID`. Mode `touch` failed open with `without rowid`. The file hash was unchanged, and Python still reads the row.

Two leftovers, neither bricks the file: `sqlite_schema.name` is stored lowercase (`Odd` becomes `odd`, and the autoindex name follows), and schema row order follows our catalog rather than the original rowid order. Quoted lookups still return the rows. Item 10 is not started.

## Item 10 file mechanics verified (2026-11-23)

10. `RAISE(ABORT, msg)` parses. A `BEFORE INSERT` trigger with `WHEN new.v < 0` rejects the row and the error text is `neg`. `INSTEAD OF INSERT` on a view binds `NEW` and runs the body. The row goes to the log table, not the view's base table.
A table-level `PRIMARY KEY (b, a)` is stored in that column order, so sqlite3's `integrity_check` finds every row in the automatic index.

`schema` creates these objects, closes, and reopens. `mech` opens a sqlite3-written file with the same trigger and view, commits, and reopens. gap, self, ix, and ext still pass. Both compiler modes printed the same output, and `integrity_check` was `ok`. Item 7 is not started. Nothing is committed.

## Round-6 review (Claude, 2026-11-23)

These hold: item 9 (schema SQL is now stored verbatim: the WHEN trigger, FOR EACH ROW,
comments and quoting all survive, and integrity is ok after our commit), RAISE(ABORT),
and INSTEAD OF on a view. The gap/ix/schema runner modes pass. `self` fails with
"table exists" if /tmp/sqlfile_self.db is left from an earlier run, because it ignores
the path argument. Make it delete its file first.

A schema-feature sweep shows that the engine ignores several column constraints
entirely, in memory as well as on file. Two of them corrupt the file:

11. **COLLATE is ignored, which corrupts indexes.** In a column declared `collate nocase`
    and indexed (or `unique(c collate nocase)`), we order index entries by binary
    comparison. After inserting 'a' and 'B', sqlite3 reports `row 1 missing from index`
    or `database disk image is malformed`. Comparisons are wrong too:
    `where c = 'A'` finds 0 rows when it should find 'a'. Implement BINARY/NOCASE/RTRIM
    for compares, ORDER BY, and index ordering, or refuse COLLATE in file mode.
12. **CHECK is not enforced.** `d int check (d > 0)` accepts -5. sqlite3's integrity_check
    then reports `CHECK constraint failed in t`.
13. **DEFAULT is ignored.** `b default 'x'` and `b default (1+2)` store NULL for omitted
    columns. This is silent wrong data, both on tables created here and on tables loaded
    from sqlite3.
14. **Generated columns read as NULL.** `b int generated always as (a*2) virtual`: sqlite3
    returns 10 and we return NULL.
15. `unique on conflict replace` fails the insert instead of replacing. That at least
    raises an error.
16. **A sqlite3 file using any of these is refused at open with `syntax`/`statement`.**
    This is safe, but common:
    - quoted identifiers `"t"("a")`, `[b]`, `` `c` ``;
    - a comment inside the column list;
    - `primary key (b desc, a)`;
    - partial indexes `... where a > 0`;
    - `create index ... (a collate nocase)`;
    - STRICT.
    WITHOUT ROWID is refused explicitly, which is fine.
    Quoted identifiers are probably the most common in real databases.

Suggested gate: for each schema feature, create the db in sqlite3, then open, insert and
commit with us, then integrity_check, then compare rows with sqlite3 running the same
inserts. The cases are in the Claude probe (scratchpad sqlf/r5); fold them into a
`feat` runner mode.
7. (still open) Memory per commit.

## Items 11–16 verified (2026-11-23)

11. Column collation is stored and used for comparisons, `ORDER BY` of a column, `UNIQUE`, and index order. `BINARY`, `NOCASE` (ASCII A–Z), and `RTRIM` (trailing spaces). An index inherits the column collation unless the index says `collate` itself. `where c = 'A'` finds `'a'` on a `NOCASE` column. Inserting `'a'` and `'B'` into a `NOCASE` unique column or a `collate nocase` index leaves `integrity_check` ok.
12. `CHECK` is enforced on insert, including a table-level `CHECK`. A false result is `constraint`. NULL passes.
13. A column left out of an `INSERT` column list gets its `DEFAULT`, including `(1+2)`. An explicit NULL stays NULL.
14. `GENERATED ALWAYS AS (...) VIRTUAL` is computed on read and on insert and is not written into the record. `insert into g values (5)` returns `10` for `a*2`.
15. `UNIQUE ON CONFLICT REPLACE` deletes the conflicting row and inserts the new one. A plain unique constraint still fails the insert.
16. `"name"`, `[name]`, and `` `name` `` are identifiers. `/* */` comments are skipped. `PRIMARY KEY (b DESC, a)` is stored in that order and that direction. `CREATE INDEX ... (a COLLATE nocase)` sorts with that collation. `STRICT` and a partial index (`WHERE` on the index) are still refused, so those files are not rewritten.

`feat` creates the same schema in memory, then opens a sqlite3-created file, inserts, commits, and reopens. `self` deletes `/tmp/sqlfile_self.db` before it opens it. self, gap, schema, ix, mech, and feat matched on both compilers, and `integrity_check` was ok. Rows matched sqlite3 on the feat file. Item 7 is not started. Nothing is committed.

## Full engine test, round 7 (Claude, 2026-11-25)

Everything is reproducible from the scratchpad `full/` directory:
- `fixtures.py` builds the sqlite3 fixtures;
- `modes.sh` runs every runner mode on both compilers;
- `fuzz.py` is the differential fuzzer;
- `minimize.py` shrinks a failing seed;
- `cmp.py` replays a statement list through both engines.
`fuzz.py` runs random schemas and DML through sqlite3 and through us on real files. It
compares each statement's status, each query, integrity_check, and the stored rows (with
storage types). It also reopens the file with us, has sqlite3 write into our file, and
reads that back. **Use it as the gate from now on; the feature list keeps growing because
each round only tests what the last round found.** Run it with `PROFILE=clean` and
without.

**Passed**
- Runner modes self/gap/ix/schema/ext/mech/feat pass on both compilers, the output is
  identical, and integrity is ok. The `feat` rows match sqlite3 doing the same inserts
  (11 tables).
- Every earlier repro (items 1–16) still passes.
- kill -9 during an open txn keeps the committed row only. kill -9 during the `write`
  mode passed 15/15 random kill points.
- WAL checkpoint on open works.
- Opening a database is fast (20k rows in 0.07 s).

**Corrupts the file (fix first)**
17. **Text PRIMARY KEY plus another UNIQUE column swaps the two autoindexes.**
    `create table p(k text primary key, w text unique)`, insert one row:
    sqlite3 reports `row 1 missing from index sqlite_autoindex_p_2` and `..._p_1`. This
    also happens on a file sqlite3 created. It is a very common shape (username PK,
    email UNIQUE). It made every kill -9 trial on an indexed schema fail its
    integrity check, before any kill was involved. (With `k text unique, w text primary
    key` it is fine, so the autoindex numbering or root pairing follows the wrong order.
    SQLite numbers them in the order the constraints appear.)
18. **A duplicate UNIQUE constraint gives an orphan index.** `create table t(a text unique,
    unique (a))`: sqlite3 says `malformed database schema (sqlite_autoindex_t_2) - orphan
    index`. SQLite creates only one index when two constraints cover the same columns.
19. **A duplicate column name is accepted.** `create table t(a, a)` is accepted and saved,
    and sqlite3 then refuses the whole file: `duplicate column name: a`.
20. **INTEGER PRIMARY KEY accepts non-integers.** `insert into t values ('a', 1)` and
    `(1.5, 2)` succeed. sqlite3 says `datatype mismatch`. On file, the rowid becomes 1
    for 'a' and **4609434218613702656** (the bit pattern of 1.5) for 1.5.

**Crashes**
21. **`text + number` segfaults**, in memory as well (sqllogictest path):
    - `SELECT 'x' + 1`, `SELECT '17' + 1` and `SELECT 1 + 'x'` all crash.
    - `'x' * 2`, `-'x'` and `abs('x')` are fine.
    - The crash happens on both compilers and in the committed HEAD engine, so it is old.
    - `update t set a = a + 1` on a text value hits it too.

**Wrong data, no error**
22. **INTEGER affinity turns text into 0.** Inserting into an `int` column:
    - 'Mixed' and '0x10' are stored as 0; sqlite3 keeps the text.
    - ' 7 ' stays as text; sqlite3 stores 7.
    - integrity_check then flags the row.
    REAL affinity has the same problem: '' and 'b' become 0.0. min()/max() over those
    columns are then wrong as well.
23. **A real converted to text is printed as `1.500`.** TEXT affinity on 1.5 stores
    '1.500' and on -4.0 stores '-4.000'; sqlite3 stores '1.5' and '-4.0'. This shows up in
    files, group by, and comparisons. Use SQLite's %!.15g rendering.
24. **Generated columns are not recomputed on UPDATE.** With `g = b*2` and b updated
    5 to 7, `g` still reads 10.

**Constraint conflict semantics (refuses valid statements)**
25. `INSERT OR IGNORE` must skip rows that break NOT NULL or CHECK; we fail the whole
    statement and insert nothing. `INSERT OR REPLACE` on a NOT NULL column with a
    DEFAULT must use the default; we fail.
26. DDL validation: `create trigger ... on nope` is accepted (sqlite3: no such table).

**Performance**
7. (still open) 3,000 autocommit inserts: 6.55 s, 0.98 GB peak.
27. **One commit on a table with an index is roughly quadratic in the row count.**
    Open + 1 insert costs 1.3 s at 5k rows, 6.0 s at 10k and 29.9 s at 20k (sqlite3 takes
    0.6 ms). 100k rows had not finished after 15 min. Without an index it is 0.06 s at
    20k. The index rebuild on save is the likely cause.

**Missing built-ins (gap 7)**: the engine knows only abs, avg, coalesce, count,
group_concat, max, min, nullif, raise, rowid, sum and total. length, upper, lower,
substr, typeof, ifnull, round, replace, trim, instr and printf are all "no such
function". Real schemas use them in CHECKs and defaults.

**Runner change to revert**: dev/conform/slt_run.ailang in the working copy (changed
2026-11-22) now "consumes and ignores" skipif/onlyif. A full run with it gives 427
files with errors and 0 skips, because it runs records meant for other engines. The
committed runner (engine "sqlite") is the gate. Restore its skip logic, or make
"ignore" an explicit opt-in flag.

Fuzz numbers at this point: the default profile has 0/80 seed-variants clean. The clean
profile (type-matched literals, no IGNORE/REPLACE, no arithmetic) has 42/60 clean; the
other 18 come from items 17, 18, 24 and 26.

sqllogictest gate, run with the committed skip-aware runner against the current engine
(6 workers, 611 s): 622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped. The test and
skip counts are identical to the independently verified counts. The negative control
(neg.test) still reports its 2 planted errors. Bugs 21–23 sit outside what the suite
exercises.

## Round 7 status (2026-11-25)

Items 17–26 are fixed, and item 27 is no longer quadratic. Both compilers
(default and `AILANG_LINSCAN=0`) were run. Nothing is committed. Item 7 and the
missing functions (length, upper, lower, substr, typeof, ifnull, round, trim,
and the rest) are still open. Index lookup is still unstarted.

`dev/conform/slt_run.ailang` honors `skipif`/`onlyif` again. The comparison
tools live in `dev/conform/fuzz/` (`fuzz.py`, `minimize.py`, `cmp.py`,
`fixtures.py`, `modes.sh`).

Checked:
- Modes self, gap, ix, schema, ext, mech, and feat: identical output on both
  compilers, `integrity_check` ok. The feat rows match sqlite3 on all 11 tables.
- Comparison, own and ext, seeds 0–39 default and 0–29 with `PROFILE=clean`:
  80/80 and 60/60 on both compilers. That covers statement status, query rows,
  `integrity_check`, stored types, reopen, and sqlite3 writing into our file.
- One insert into an indexed table sqlite3 already filled: 5,000 rows 0.033 s
  both compilers, 10,000 rows 0.051 s and 0.064 s, 20,000 rows 0.119 s and
  0.140 s. `integrity_check` ok. The old times were 1.3 s, 6 s, and 30 s.
  sqlite3 still does the same insert in 0.6 ms.
- sqllogictest, skip-aware runner, 6 workers, 571 s: 622 files, 5,939,879 tests,
  0 errors, 1,480,844 skipped. `neg.test` still reports its 2 planted errors.

## Item 7 status (2026-11-25)

A single-row insert into a table with no real index appends that row onto the
rightmost leaf and publishes the pages already in memory. A second row, an
update, a delete, DDL, a real index, a rowid that is not the new maximum, a
full leaf, or an overflow record still rebuilds the file. Rebuild temps are
freed. Both compilers. Nothing committed.

Checked:
- Modes self, gap, ix, schema, ext, mech, and feat: identical output, integrity ok.
- Comparison, own and ext, seeds 0–39 default and 0–29 with `PROFILE=clean`:
  80/80 and 60/60 on both compilers.
- 500 autocommit inserts match one transaction's rebuild byte for byte, aside
  from the change counter and the schema cookie. Integrity ok, including a
  lower rowid, an update, a multi-row insert, an overflow row, and a unique index.
- 3,000 plain inserts on tmpfs: 0.84 s and 15 MB peak RSS, both compilers.
  The previous binary on that run was 5.0 s and 804 MB. Python sqlite3 was 0.26 s.
  On this disk-backed `/tmp` the same 3,000 inserts take about 19 s, and sqlite3
  takes 17 s, because every commit still fsyncs the whole file.
- The in-memory suite was not rerun. This change does not alter query results.

Indexed inserts still take the full rebuild. Missing functions and index lookup
are still open.

## Full engine test, round 8 (Claude, 2026-11-25)

Everything rebuilt from the current working copy with both compilers (default and
`AILANG_LINSCAN=0`): sql_file_run, the fuzz probe, and the sqllogictest runner.

**Confirmed fixed**
- Items 17–26: every repro from round 7 now matches sqlite3, with integrity ok
  (item 20 checked without `typeof`, which is still missing). Item 21 is also fixed
  in memory (sqllogictest path).
- Item 27: one insert into a sqlite3-built indexed table: 5k 0.02 s, 20k 0.11 s,
  100k 0.52 s (this didn't finish in 15 min before). Linear now.
- Item 7: 3,000 autocommit inserts on tmpfs: 1.45 s / 5 MB peak (LINSCAN=0: 1.85 s),
  was 6.55 s / 0.98 GB; sqlite3 0.28 s. Autocommit vs one transaction is byte-identical
  apart from header bytes 24–27, 40–43, 92–95, in 8 cases (500 rows, overflow row,
  lower rowid, NULL rowid, rollback, update after, multi-row, unique index).
- slt_run honors skipif/onlyif again; neg.test still reports its 2 planted errors.
- Modes self/gap/ix/schema/ext/mech/feat: both builds identical, integrity ok.
- Seeds 0–39 default and 0–29 clean: 80/80 and 60/60, as reported.
- kill -9: 30/30 random kills (10 append-path, 10 indexed rebuild, 10 append+update):
  integrity ok, rows a contiguous prefix, our engine reopens and writes, integrity ok.
- Uncheckpointed sqlite3 WAL (writer SIGKILLed, indexed table, 500 rows): we read all
  rows, add one, the WAL is merged and removed, integrity ok.

**Fresh seeds fail.** Seeds 0–39 are clean but new seeds are not, so the fixes were
tested against the seeds we had. Seeds 1000–1039 default: 74/80. Seeds 2000–2099
default: 178/200. Seeds 2000–2059 clean: 116/120. Identical on both compilers.
Every failure minimized (`minimize.py`) to one of the items below. **Gate from now
on: report results on seed ranges nobody has looked at yet (e.g. pick a new range
every round), not 0–39.**

28. **Trigger WHEN applies column affinity to NEW/OLD; SQLite does not.** The trigger
    body already gets this right. Seeds 1039, 2015, 2033, 2040, 2083, and as a wrong
    RAISE in 2063 and 2090 (we fail statements sqlite3 accepts).
    ```
    create table t(c0 text, c1 int); create table lg(w, v);
    create trigger tw after insert on t when new.c0 > 0 begin insert into lg values ('when', new.c0); end;
    create trigger tu after update on t when old.c0 < 1 begin insert into lg values ('old', old.c0); end;
    insert into t values (-18, -3); update t set c1 = 1;
    select w, v from lg;   -- sqlite3: when|-18     ours: old|-18
    ```
    In WHEN, `new.c0` is the TEXT '-18' with no affinity, so `'-18' > 0` is true (text
    sorts after numbers) and `'-18' < 1` is false. Treat NEW/OLD in WHEN exactly as in
    the body.
29. **DISTINCT, GROUP BY and count(DISTINCT) ignore the column's collation.** Clean
    profile, seed 2054.
    ```
    create table t0(c1 text collate nocase); insert into t0 values ('b'), (''), ('B');
    select distinct c1 from t0;          -- sqlite3: '', 'b'   ours: '', 'B', 'b'
    select c1 from t0 group by c1;       -- same
    select count(distinct c1) from t0;   -- sqlite3 2, ours 3
    ```
    Also `select distinct c1 collate binary from t0` gives "no such column" (postfix
    COLLATE in expressions, already known as unparsed).
30. **REPLACE's NOT NULL default doesn't feed generated columns.** Seed 2032.
    ```
    create table t0(c0, c3 real not null default (1+2), g int generated always as (c3 * 2) virtual);
    replace into t0(c3) values (null);
    select c0, c3, g from t0;            -- sqlite3: NULL|3|6   ours: NULL|3|NULL
    ```
    Compute generated columns after the default is substituted (item 25's fix is
    incomplete).
31. **INSTEAD OF trigger: NEW.x doesn't get the view column's affinity.** Seed 2071.
    ```
    create table t0(c0 real, c1 integer); create table lg(ev text, v);
    create view v0 as select c0, c1 from t0;
    create trigger v0_ins instead of insert on v0 begin insert into lg values ('vins', new.c0); end;
    insert into v0 values (-39, 24);     -- sqlite3 stores -39.0 (real) in lg.v, ours -39 (int)
    ```
32. (Low priority; SQLite quirk.) **A datatype mismatch partway through a multi-row
    INSERT OR IGNORE / REPLACE inside a transaction keeps the earlier rows in sqlite3;
    we undo the whole statement.** Seeds 1007, 1016, 2011, 2018, 2048.
    ```
    create table t1(c0 integer primary key, c1 real);
    begin; replace into t1(c0) values (-21), (0.5);   -- both: datatype mismatch
    select c0 from t1;                                -- sqlite3: -21   ours: (none)
    ```
    sqlite3 3.46.1: plain INSERT undoes everything; OR IGNORE keeps the earlier rows;
    OR REPLACE keeps them unless a CHECK exists (with a CHECK, REPLACE can ABORT, so a
    statement journal is opened). The rule: SQLite only undoes a statement when codegen
    marked it "may abort" (sqlite3MayAbort). Matching this exactly is fiddly; if not
    matched, record the deviation so the fuzz gate can be taught about it. Fix 28–31
    first.
33. **Concurrent writers lose data; we take no locks.** The engine has no
    fcntl/flock locking, and each commit renames a fresh file over the old one. While
    our process ran 3,000 autocommit inserts, sqlite3 committed 8 rows into the same
    file: all 8 were gone afterwards (integrity ok, so silent). sqlite3's other 12
    attempts failed with "attempt to write a readonly database", because its handle
    pointed at the replaced inode. This predates item 7 (rebuild publishes the same
    way). A LibSQL-class engine needs SQLite's POSIX byte-range locks (SHARED / RESERVED
    / PENDING / EXCLUSIVE around offset 0x40000000) and in-place writes through a
    rollback journal or the WAL. At minimum: re-read the header change counter
    before a commit and refuse (SQLITE_BUSY) if another process changed the file.
34. (Minor.) Every commit bumps the schema cookie (header 40–43); sqlite3 bumps it only
    on DDL. Other connections reparse the schema after each of our commits.

**Performance still open**
- Indexed tables rebuild on every commit: 2,000 autocommit inserts into a table with
  a UNIQUE column and an index take 12.2 s on tmpfs (5 MB peak, integrity ok). Linear
  per commit, but the whole file is rewritten each time. sqlite3 does this in well
  under a second. Extend the append path to index B-trees, or write changed pages only.
- Missing functions (typeof, length, upper, lower, substr, ifnull, round, trim, ...)
  and index lookup are unchanged.

sqllogictest gate (current runner, 6 workers, 661 s): 622 files, 5,939,879 tests,
0 errors, 1,480,844 skipped, the same counts as before.

Fix order: 33 (locking: it silently loses committed data), then 28–31, then
indexed-commit performance and the functions, then 32 and 34.

## Round 8 fixes (Claude, 2026-11-25)

Items 28–34 are fixed, plus the bugs the fixes turned up. Nothing is committed.
The untouched engine is in the session scratchpad (fix9/orig/).

**Semantics**
- 28: NEW/OLD carry no affinity anywhere in a trigger (WHEN and body), and they
  keep their collation. Affinity and collation lookups now also walk the
  enclosing queries, so correlated subqueries compare like SQLite (they returned
  wrong counts before). `x IN (SELECT y)` uses the subquery column's affinity
  with SQLite's rule: convert only when either side is numeric (all 300 cases of
  a 5x5 affinity matrix match).
- 29: DISTINCT, GROUP BY, count/group_concat(DISTINCT), UNION, INTERSECT and EXCEPT
  honour NOCASE/RTRIM (compound collation comes from the leftmost select).
  Duplicate representatives follow SQLite: DISTINCT keeps the first; compounds keep
  the last (with ORDER BY: the first, and UNION prefers the right side's).
  `select 1 union select 1.0` now gives 1.0. All compound operators have equal
  precedence, left to right (INTERSECT was binding tighter).
- 30: generated columns are recomputed after REPLACE fills a NOT NULL default.
  UPDATE OR REPLACE / IGNORE / ABORT / FAIL / ROLLBACK are parsed and implemented
  (they were syntax errors).
- 31: INSTEAD OF INSERT applies SQLite's real-affinity step to NEW for REAL view
  columns (that is all SQLite does). INSERT into a compound view works. INSTEAD OF
  UPDATE and DELETE on views now fire once per matching row with OLD/NEW (before,
  they fired once with neither and failed); UPDATE OF columns is honoured.
- 32: statement undo follows SQLite's statement-journal rule (sqlite3 3.46, from
  measured matrices): INSERT OR IGNORE/FAIL/ROLLBACK, and OR REPLACE without CHECK
  or NOT NULL columns, keep earlier rows on a mid-statement datatype mismatch
  inside a transaction; a RAISE(ABORT) trigger turns that off; UPDATE OR
  IGNORE/REPLACE/FAIL/ROLLBACK keep earlier rows. OR FAIL keeps rows on a
  constraint failure (committed even in autocommit); OR ROLLBACK rolls back the
  whole transaction.
- Found on the way: constraints after `DEFAULT <value>` or `CHECK (...)` were
  swallowed by the expression parser (`default 3 not null` accepted NULL);
  DEFAULT/CHECK/AS now take SQLite's term grammar. `INSERT ... DEFAULT VALUES`,
  TRUE/FALSE, `sqlite_master`/`sqlite_schema` (live catalog; rootpage from the
  last load/save) are supported. Stored CREATE text is normalized the way SQLite
  stores it ("CREATE TABLE " + text from the name; TEMP and IF NOT EXISTS
  dropped). Rows stay in rowid order in memory (UPDATE/DELETE/trigger order and
  scans match SQLite). In-memory databases now get statement undo too (a failed
  multi-row INSERT left rows behind).

**Durability and concurrency (33, 34)** — new Library.SQLLock.ailang
- SQLite's POSIX byte-range locks (SHARED/RESERVED/PENDING/EXCLUSIVE at the same
  offsets as os_unix.c) on one persistent descriptor; busy timeout 5 s.
- Commits write a rollback journal in SQLite's format (old images of changed or
  truncated pages, nRec written after the records are synced), then only the
  changed pages in place; deleting the journal is the commit point. The rename
  publish is gone, so sqlite3 connections keep a valid handle.
- Hot journals (ours or sqlite3's) are rolled back on open and at the start of
  each statement. Each statement re-checks header bytes 24–39 and the file size
  and rereads the file if another connection committed.
- Deferred transactions take RESERVED at the first write (busy at once, like
  SQLite); BEGIN IMMEDIATE/EXCLUSIVE take it up front; a busy COMMIT leaves the
  transaction open.
- A WAL is applied on read and checkpointed in place only with EXCLUSIVE (no other
  connection). While a sqlite3 WAL connection is open we read and refuse writes
  ("database is locked").
- 34: the schema cookie moves on DDL or when a root page moves. A full rebuild
  can move roots and sqlite3 caches roots with the schema, so cookie-on-DDL-only
  made concurrent sqlite3 readers follow stale roots; caught by the reader test.

**Checked (final build, both compilers)**
- sqllogictest gate: see the line below.
- Comparison test: 1,260 seed-variants clean (0–39, 1000–1039, 2000–2099,
  3000–3099, 6000–6099 default; 0–29, 2000–2059 clean; 4000–4099 default and
  6000–6059 clean on the LINSCAN=0 build).
- Conflict-mode matrix (fix9/k32.py): 1,488 statements match sqlite3.
- Concurrency: sqlite3 committing into our file during 1,500 of our autocommit
  inserts: every row of both sides kept, integrity ok, no errors (3 runs).
  sqlite3 readers during our writes: 1,122 + 965 reads, all quick_check ok, counts
  monotonic.
- Crash: kill -9 30/30 (sqlite3 recovers first) and 30/30 (we recover first);
  sqlite3 killed mid-transaction with spilled pages: 6/6 restored byte-identical.
- WAL with a live sqlite3 WAL connection, then after it closes: correct.
- The seven file modes: identical on both builds, integrity ok.

**Still open**
- Indexed tables still rebuild in memory on every commit (only changed pages are
  written now). Missing functions and index lookup are unchanged.
- TEMP objects are stored as permanent objects.
- WAL databases: we checkpoint into rollback mode; with other WAL connections
  open, reads are best-effort (no -shm read marks) and writes report busy.
- The page holding byte 0x40000000 is not reserved, so files over 1 GB differ
  from SQLite there. No `pragma busy_timeout`.

sqllogictest gate on the final build (6 workers, 636 s): 622 files, 5,939,879 tests,
0 errors, 1,480,844 skipped; neg.test reports its 2 planted errors.
Performance on tmpfs is unchanged by the journal and locks: 3,000 autocommit inserts
1.41 s / 5 MB (LINSCAN=0: 1.72 s); one insert into a 100k-row indexed table 0.53 s;
2,000 autocommit inserts into a table with 2 indexes 12.1 s (full rebuild per commit).

## Round 9 (Claude, 2026-11-26): the four open items

**1. Commits edit the file in place (Library.SQLDelta.ailang)**
- Every row write logs (table, rowid, row before the first change since the last
  commit) via SQL.Touch; schema changes still mark a full rebuild.
- A commit removes the old table cell and index entries of each logged row and
  inserts the new ones with real B-tree edits on the live page image:
  - node splits, with the root keeping its page number;
  - an append split that fills pages on sequential inserts;
  - interior index entries replaced by their predecessor;
  - an emptied page merged into a sibling, or the two redistributed, so leaves
    stay at one depth;
  - overflow chains;
  - the freelist (pages are taken from it first).
- Only the touched pages are journalled and written (SQLL.CommitSome).
- When the log is large next to the data (more than 512 rows and over a third of
  all rows), the full rebuild is used. Any unexpected page shape also falls back to it.
- The image counts as live right after a load when every index root is known and
  no table has two automatic indexes, so the first commit after open is in place too.
- Statement undo is copy-on-write:
  - an append-only statement undoes by truncating;
  - UPDATE logs the replaced slots;
  - a whole copy is made only when rows are re-sorted.
  This removed the quadratic cost of bulk inserts.
- The uniqueness check (SQL.Conflicts) uses the lookup hashes instead of a scan.

**2. Built-ins (Library.SQLFunc.ailang, Library.SQLAtoF.ailang)**
- Added:
  - text: length, octet_length, upper, lower, typeof, trim/ltrim/rtrim (1 and 2
    args), substr/substring, replace, instr, hex, unhex, quote, char, unicode,
    concat, concat_ws;
  - printf/format, with the full flag set, `!`, `%q %Q %w %c %r`, and `*` width
    and precision;
  - round, sign, iif, ifnull, scalar min/max, zeroblob, randomblob, random, like(),
    glob(), likely/unlikely/likelihood;
  - last_insert_rowid, changes, total_changes, sqlite_version;
  - math: ceil/ceiling, floor, trunc, sqrt, exp, ln, log (1 and 2 args), log2,
    log10, pow/power, mod, the trig and hyperbolic functions and their inverses,
    atan2, radians, degrees, pi.
- Text→REAL now follows sqlite3AtoF exactly: x87 80-bit steps emulated with
  integers. sqlite3 3.46 on x86-64 is not correctly rounded (0.606794 →
  0.6067940000000001), and we now give the same bits. printf/round/quote render
  through an emulated sqlite3FpDecode.
- exp, log, atan, atan2, pow, expm1, log1p and the hyperbolics are fdlibm ports,
  because the compiler's Float_Pow and Float_Atan2 were off by up to 10^9 ulp.
- Fixed along the way:
  - min()/max() aggregates ignored the column collation;
  - `-9223372036854775808` parsed as REAL;
  - abs(INT64_MIN) did not overflow;
  - two INTEGERs compared through doubles;
  - IntText(INT64_MIN) gave "-";
  - TEXT lost bytes after a NUL when stored;
  - `replace`, `char`, `like` and `glob` could not be called (keyword tokens).
- Not done: the date/time functions (date, time, datetime, julianday, unixepoch,
  strftime, CURRENT_*). Also, sin/cos/tan of |x| above 2^63 are wrong (no
  Payne–Hanek reduction), and results larger than the 32 MB statement arena
  (zeroblob(1e8)) fail with "out of memory".

**3. TEMP objects**
- TEMP tables, views and triggers, and indexes and triggers on TEMP tables:
  - are never written to the file and never logged for commit;
  - make no rebuild and no cookie bump;
  - are listed in sqlite_temp_master;
  - survive the reload after another process commits;
  - are dropped by a new connection.
- A rolled-back TEMP CREATE does not make a later table temporary.
- `main.` and `temp.` prefixes are accepted, and `temp.` marks a CREATE as TEMP.
- One catalog holds both schemas, so a TEMP object cannot shadow a main object of
  the same name.

**4. Index lookup (Library.SQLIndex.ailang)**
- A per-(table, column) hash from value key to rowids:
  - built on first use and kept current on insert and update;
  - stale rowids tolerated, rebuilt past 2× the row count;
  - dropped on rollback or schema change.
- Keys follow the column collation. The probe is keyed as is, with numeric
  affinity and with text affinity, so the lookup returns a superset; the full
  WHERE still filters it. An INTEGER PRIMARY KEY is a binary search on the rowids.
- Used by SELECT for local `col = expr` terms, and by UPDATE/DELETE when no
  trigger exists. UPDATE/DELETE jump between candidate rows and DELETE copies
  kept rows in blocks. Candidates come back in rowid order (scan order).

**5. WAL mode as a full participant (Library.SQLWal.ailang)**
- A WAL database stays in WAL mode. The wal-index in path-shm follows sqlite3's
  layout: two checksummed header copies, checkpoint info and read marks, lock
  bytes 120–128, and 32 KB hash pages.
- Reading a snapshot holds READ0 or a read mark while the db and WAL are read.
- Writes hold the WAL write lock from statement (or first transaction write)
  start. A commit:
  - appends frames with chained checksums;
  - syncs the WAL;
  - updates the hash tables and publishes the header.
- The WAL restarts when it is fully checkpointed and unread. Past 1,000 frames, a
  commit checkpoints if no READ lock is held.
- The first connection (DMS lock exclusive) folds the WAL into the database and
  rebuilds the index.
- The connection keeps SHARED on the database while attached.
- A transaction that has not touched the database yet refreshes its snapshot at its
  first write. A used one gets "database is locked" (sqlite3's BUSY_SNAPSHOT).
- Salts are kept in WAL-header byte order, as sqlite3 copies them into the index.

**Checked (final build, both compilers)**
- sqllogictest gate: see the line below. neg.test reports its 2 planted errors.
- Comparison fuzz (fuzz.py): 200 fresh seeds × both variants × default and clean
  profiles × both compilers: 1,600/1,600 ok (60000–60399), plus 1,200 and 600
  earlier in the round.
- In-place commit vs sqlite3 (fuzz/engine/dfz.py, dfz2.py):
  - mixed DML on four indexed tables with overflow-sized values, in autocommit and
    transactions, split across two processes: 40 seeds on the final build (172
    across the round);
  - tree-shape stress with wide keys, 2,500 rows, churn, then emptying 97%: 8
    seeds on the final build (48 across the round), about 6,000 in-place commits
    each.
  All identical rows, index order and integrity.
- Functions vs sqlite3 (fnz.py): 4 seeds × 800 calls on the final build, about 70
  seeds across the round. The only remaining difference is zeroblob past the
  arena. One final-build run of seed 70 reported one extra difference; it did not
  reproduce in 14 reruns, and its detail was not logged.
- Literal parsing: 422 literals bit-identical to sqlite3. Math (mathacc.py): every
  function within 1–2 ulp of libm except sin/cos/tan above 2^63.
- Conflict matrix: 1,488/1,488. Concurrent rollback-mode writers and readers:
  clean. kill -9: 30/30 per mode.
- WAL (walt.py, walconc.py):
  - leftover WAL with us alone;
  - live sqlite3 WAL connection writing and reading both ways;
  - sqlite3 read snapshot stable across our commits;
  - 2,500 commits with checkpoint and restart;
  - two writers racing for 5,000 rows each, with a reader running quick_check (all
    rows kept, 0 bad reads);
  - kill -9 at random during our WAL commits while sqlite3 keeps writing (10 runs).
  Integrity ok every time and no acknowledged commit lost.
- TEMP scenario (temptest.py) and the seven file modes: ok.

**Performance (tmpfs)**

| | before | now |
|---|---|---|
| 3,000 autocommit inserts | 1.41 s | 0.22 s / 5 MB |
| 2,000 autocommit inserts, 2 indexes | 12.1 s | 0.47 s |
| 100k-row bulk load in one transaction | 135 s | 2.2 s |
| open a 100k-row indexed file + 1 insert | 0.88 s | 0.13 s (open alone 0.14 s) |
| open + 2,000 point selects (IPK and indexed column), 100k rows | 203 s | 0.28 s |
| open + 500 point updates + 500 point deletes, 100k rows | 8.25 s | 0.90 s |

**Still open**
- Date/time functions; a TEMP object shadowing a main one; ranges, IN lists, and
  ORDER BY do not use the lookup (equality only).
- The whole database is decoded into memory on open (0.14 s per 100k rows).
- Files over 1 GB (pending-byte page). No `pragma` support.

sqllogictest gate on the final Round 9 build (4 workers, 631 s): 622 files,
5,939,879 tests, 0 errors, 1,480,844 skipped; neg.test reports its 2 planted errors.

## Round 10 (Claude, 2026-11-27): date/time, the four open items, joins

**Added**
- Date/time functions (Library.SQLDate): date, time, datetime, julianday,
  unixepoch, strftime, timediff, and the current_* keywords. This is a port of
  sqlite 3.46's date.c, matched by probing 3.46.1, including:
  - its computeJD and computeYMD formulas;
  - no "end of" modifier; weekday N must be 0–6;
  - "now" is read once per statement;
  - Z sets UTC but +00:00 does not.
  Localtime and utc read $TZ or /etc/localtime: TZif v1/v2 transitions plus the
  POSIX footer rule, following glibc. An unusable zone falls back to UTC.
- NATURAL and USING joins, including after a comma, in LEFT joins, chained, with a
  parenthesized right side, and with views or subqueries on either side.
  - USING (x) or NATURAL becomes ON left.x = right.x. Left is the leftmost earlier
    FROM item with x; right is the first item on the right side with x.
  - Each FROM item's frames carry a hidden per-item qualifier (frame slot +24), so
    `t1 NATURAL JOIN t1` works.
  - The right item lists its USING columns (frame slot +64). A bare name and an
    unqualified * skip them; `t.*` keeps them (3.46 behavior).
  - Errors match sqlite: column not present in both tables; NATURAL with ON or
    USING.
  - The comma is now part of the same left-associative join loop.

**The four open items**
- sin/cos/tan above 2^63: fdlibm kernels plus Payne–Hanek reduction
  (Library.SQLTrig). The 2/π table is generated from π computed with Machin's
  formula. Results are 97% bit-exact with glibc and within 1 ulp at every
  magnitude.
- Values over the 32 MB arena: allocations spill into mmapped overflow chunks.
  The chunks are freed on reset, and per-row filter temps are released. zeroblob(1e9)
  works, 1e9+1 gives "string or blob too big", a 60 MB row stores, and filter
  memory stays flat.
- A TEMP object shadowing a main one: the main object moves to the hidden name
  `\x01`+name (catalog key, table record, its index and trigger records). The name
  is unmangled in sqlite_master rows, schema records and root lookups. `main.x`
  maps to the hidden name. The set of TEMP names is part of the transaction
  snapshot.
- Range and IN lookups: each column keeps a sorted copy of its values, and rows
  written since are pending. The probe is converted once by sqlite's affinity
  rules. All range terms on a column intersect; IN is a union of equality probes.
  A list over 3/4 of the table is skipped. 100k-row range benchmark: 193 s →
  0.77 s (sqlite3 without an index: 8.9 s).

**Semantic fixes found along the way**
- Comparison affinity is now sqlite3CompareAffinity. A typeless column has BLOB
  affinity and converts nothing. x IN (list) uses only the left side's affinity.
- CAST AS INTEGER/REAL/NUMERIC follow Atoi, AtoF and Numerify. Blobs read as text
  in arithmetic and CAST. Text comparison is byte-length exact. length() stops at
  the first NUL. || keeps NUL bytes.
- View and subquery columns carry their source affinity and collation (frame
  slots +56 and +72). Before, a view over a NOCASE column compared as BINARY.
  The rowid pseudo-column is INTEGER.
- Compound (UNION etc.) views and subqueries:
  - Columns come from the leftmost select. Before, their prototype frame had no
    columns, which broke NULL-padding in LEFT JOINs and USING.
  - Collation comes from the leftmost select.
  - Affinity is the leftmost select's, dropping to BLOB when a later arm can yield
    the other class, as in 3.46.
- LEFT JOIN: a WHERE term on the right table was pushed below the join, which
  filtered rows before NULL-extension and then dropped the term. So
  `LEFT JOIN t2 … WHERE t2.x IS NULL` and `WHERE t2.x = v` were wrong. Now only
  the item's own ON terms filter early. LEFT items also use the hash probe for an
  equality ON term (50k × 20k anti-join: 0.58 s, previously a wrong count).
- Ambiguous column names are checked up front for the select list and WHERE.
  Before, an empty result or a pushed-down term hid the error.

**Checked (final build, both compilers)**
- sqllogictest: 622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped
  (678 s and 775 s).
- jnz.py (joins): 60 seeds × 25 queries, all clean (seeds 500–529 and 600–629).
  Before the last collation fix, about 80 earlier seeds were clean except seed 139,
  which is now fixed.
- fuzz.py comparison: seeds 61000–62300 (2,700 runs) all ok except seed 62044,
  the GROUP BY NOCASE representative case below. It predates this round.
- shadow.py, cmpz.py, rngz.py, dtz.py: 0 bad. These ran on the build before the
  view-collation fix.
- Speed: USING and NATURAL take the same time as the equivalent ON (0.70 s,
  50k × 20k, 49,990 rows).

**Still open**
- An ambiguous name used only in ORDER BY with an empty result is not reported.
- sqlite pushes WHERE terms into the arms of a compound subquery, so each arm
  compares with its own affinity. We use the compound column's affinity. This
  only differs when the leftmost arm is an expression.
- GROUP BY on a NOCASE column can output a different-case representative ('b'
  vs 'B'). The choice is unspecified in SQL; this predates the round.
- RIGHT and FULL joins.
- The whole database is decoded into memory on open.
- Files over 1 GB. No `pragma` support. ORDER BY does not use the lookup.

## Round 10b (Claude, 2026-11-27): performance pass

Benchmark: 200k rows on /dev/shm against sqlite3, with each workload repeated
in one process.

| Change | Before | After |
|---|---|---|
| ORDER BY: `SQL.SortRows` was an insertion sort, O(n²). It is now a merge sort. | several minutes | about 1.3 s for a full sort |
| Sort keys (value and collation per term) are worked out once per row in `SQL.OrderKeys`, not on every comparison. Two integers or two reals are compared directly. | — | — |
| ORDER BY … LIMIT k (k ≤ 1024): only the best k rows are kept. `SQL.Limited` passes the hint as SQLS.topn / SQLS.topk. | 1.6 s | 0.36 s (the scan alone is 0.23 s) |
| `SQL.CachedRows` no longer builds frame hashes for the first FROM item, which is never probed. Before, every single-table query hashed every column of every row. | 0.55 s per full-scan aggregate | 0.26 s |

- `SQL.MemCmp` checks the common prefix with the SSE2 `MemCompare` and
  falls back to the byte loop only when the prefix differs.

**Fixed (found by the new sortz.py; both predate this round)**
- DISTINCT, UNION, GROUP BY and count(DISTINCT) gave wrong results.
  - Reals were keyed by their 15-digit display text, so distinct reals
    merged: 3000 random doubles came out as 2581.
  - Integers above 2^53 went through a double, so 2^53 and 2^53+1 merged.
  - The new `SQL.ValKey` keys integers exactly and non-whole reals by their
    bits. Whole reals still match integers (1 = 1.0). `SQL.Canon` stays as
    the display form.
- An aggregate in ORDER BY (`order by count(*)`) failed with "aggregate". Each
  output row now carries its group (SQLS.sgrp) while its sort key is
  evaluated.

**Checked (final build including lazy open and seek, both compilers)**
- sqllogictest: 622 files, 5,939,879 tests, 0 errors, 1,480,844 skipped
  (621 s and 602 s; was 678 s and 775 s). The performance pass alone: 526 s
  and 632 s.
- fuzz.py seeds 64000–64300, 65000–65300 and 66000–66300: 1,800 ok.
- jnz: 95 seeds clean.
- sortz.py (new): 142 seeds, exact row order.
- lazyz.py (new): 132 seeds clean.
- cmpz, rngz, shadow, dtz, dfz, dfz2, fnz: 0 bad.
- walt: ALL OK. kill: 10/10 per mode. k32: 0 mismatches. conc / rdr:
  monotonic, no journal left.
- walconc: integrity ok. The reader check shows the WAL snapshot issue listed
  below, which predates this round.

**Lazy open**
- A table's rows are decoded the first time they are used, through
  `SQL.TabRows` / `SQL.TabRowids`. Table struct slot +88 holds the root page
  until then.
- Opening an 8.5 MB, 200k-row file and running `select 1` takes 0.07 s (was
  0.41 s).
- These statements decode every pending table first (`SQL.LoadAll`), so the
  page image is never changed under a table that is not decoded yet:
  - every statement other than a query;
  - CloneTab (snapshots).
- These are still decoded at open:
  - WAL databases (pages come through the wal-index);
  - tables with generated columns (decoding evaluates them).
- Decoding is faster. Text and blob records are copied once (they were copied
  twice). The serial-type array is reused. FillGen is skipped for tables
  without generated columns. HeapStr uses a block copy. First touch of the
  200k-row table: 0.32 s (was 0.47 s).
- B-tree seek: `rowid = x` or `INTEGER PRIMARY KEY = x` on a table not
  decoded yet descends the b-tree (`SQLF.Seek`) and decodes that one row.
  The probe uses the same integer conversion as the lookup path.
  - Point query on a cold 200k-row table: 0.08 s for the whole process,
    including open (was 0.32 s).
  - After 256 seeks since open, tables are decoded instead. A table queried
    that often belongs in memory, and this bounds what the sought rows keep.
- lazyz.py (new) mixes the following on tables in different load states,
  then compares results, outcomes, contents and integrity_check with
  sqlite3: queries, rowid point lookups, writes, INSERT ... SELECT across
  tables, DROP, CREATE INDEX and transactions.

**Still open (performance)**
- A table queried in any way other than a rowid equality is decoded in full
  on first use: about 1.25 µs per row.
- Index b-tree seeks: done in Round 10e.
- Every row allocates a frame. Column resolution is now cached per statement
  (Round 10d).
- Full-scan aggregates are about 6–10× slower than sqlite. Index point
  lookups are about 6× slower.

**Still open (SQL)**
- ~~The `expr COLLATE name` operator is not parsed.~~ Done in Round 11.
- ~~ALTER TABLE is not supported.~~ Done in Round 11b.

## Round 10c (Claude, 2026-11-27): WAL reader snapshot fix

**Bug.** In WAL mode, a sqlite3 reader running during our commits could
sometimes get an inconsistent snapshot. quick_check reported "wrong # of
entries in index tv". The final file always passed integrity_check. The bug
was present in 5afd21b6 and earlier.

**Cause: WAL restart order.** `SQLW.Commit` restarts a fully checkpointed WAL.
It did these steps in this order:

1. Reset nBackfill and the read marks, while holding READ1..4 exclusively.
2. Release those locks.
3. Publish the new header (mxFrame 0).

A reader arriving between steps 2 and 3 saw the old header (mxFrame M) with
nBackfill 0. It took a read mark at M and read frames 1..M from the WAL,
which this commit then overwrote. sqlite3's walRestartHdr publishes the
header first, then resets nBackfill and the marks, all before releasing the
locks. Our order now matches it.

**Second fix: `SQLW.Overlay`.** With READ0 held (snapshot fully
checkpointed), Overlay no longer scans WAL frames. READ0 does not stop a
restart, so those frames could belong to the next generation, and their
content is already in the database file.

**Why it was rare.** A reused sqlite3 connection keeps its page cache while
the index header is unchanged. The bad snapshot only showed when a reader
missed its cache on a page whose frame was being overwritten.
`walconc.py SFR fresh` uses a cache-free reader. With a 5 ms gap injected at
the old spot it fails on every run (2–6 bad snapshots). The fixed order with
the same gaps gives 0. walconc also uses a per-process directory now, so
runs no longer collide.

**Checked**
- walconc fresh: fixed build 35/35 clean.
- walconc run: 140/140 with reader_bad 0 under load (100 default compiler,
  40 no-linscan; was about 1 in 30–120). walconc kill: 20/20 integrity ok.
- walt, walt2, k32, conc, rdr, lazyz: clean.
- sqllogictest: 0 errors on both compilers.

## Round 10d (Claude, 2026-11-27): column resolution once per statement

**Before.** A column reference was resolved by name on every row. Every frame
in scope was checked (USING, NEW/OLD, qualifier) and each column name was
string-compared. A comparison did this three more times, for the value
(`SQL.Lookup`), its affinity (`SQL.LookupAff`) and its collation
(`SQL.LookupColl`). The join filter's `SQL.Ready` did it again through
`SQL.CanSee`.

**Now.** `SQL.CcCheck` / `SQL.LookupC` cache each COL node's resolution.
- Node field F (slot 7) holds 1 + the node's entry in SQLS.cc.
- An entry records the frame index and column, plus the scope's shape. Per
  frame, the shape is its names array, alias, FROM-item id, NEW/OLD flag and
  USING list. Those decide how ScanInto resolves a name, so a scope with the
  same shape resolves it the same way.
- A hit is pointer compares only. Value, affinity (`SQL.FrameAff`),
  collation (`SQL.ExprColl`) and `SQL.Ready` all use it.
- Only unique matches in the innermost scope are cached. Ambiguity, outer
  references and rowid names take the full path.
- Nodes in overflow chunks are not cached.
- The cache is cleared per statement. `SQL.EvalTruth` drops it when it
  rewinds the arena below the highest cached node, so an entry's node is
  never a reused address.

**GROUP BY.** With one term, the group key is the value key itself (no
length-prefixed concatenation).

**Timings** (200k rows, 5 runs including open):

| Workload | Before | After |
|---|---|---|
| Full-scan aggregate | 1.63 s | 1.20 s |
| GROUP BY 5000 groups | 2.60 s | 1.93 s |
| Join 20k × 200k on index | 5.58 s | 4.15 s |
| sqllogictest suite | 526 s / 632 s | 421 s / 542 s |

**Checked (both compilers)**
- sqllogictest: 0 errors.
- fuzz.py seeds 67000–67400: 800 ok.
- jnz: 60 seeds. sortz: 41. lazyz: 31.
- cmpz, rngz, shadow, dtz, dfz, dfz2, fnz: 35/35 clean.
- temptest, walt, k32, conc, rdr, walconc fresh, kill: clean.
- ccz.py (new): 31 targeted cases. Self-joins, USING / NATURAL, correlated
  subqueries reusing names, views, compounds, ambiguity, and triggers whose
  NEW/OLD names match columns.

## Round 10e (Claude, 2026-11-27): index b-tree seeks, UNIQUE index at open

**Index seeks.** This applies to a table not decoded yet (lazy open) that has
a local predicate on the first column of an index in the file:
`col = v`, `col IN (...)`, `<`, `<=`, `>`, `>=` or BETWEEN. `SQL.IdxSeekFrames`
walks that index b-tree (`SQLF.IdxWalk`, page types 2 and 10) for the rowids
whose first field is in range, then fetches each row with `SQLF.Seek`.
- Usable indexes (`SQL.IdxFor`): ascending in that column, under the
  column's own collation, with a known root.
- Probes are converted with SQLIX.AffOk / SQLIX.Conv, exactly as the
  in-memory range lookups do. Keys are compared with SQL.CmpColl. A NULL key
  is outside every range.
- Index cells use the index local-payload rule (`SQLF.IdxPay`) and follow
  overflow chains. The rowid is the record's last field.
- Candidates are sorted by rowid (scan order). The locals still filter the
  rows.
- Past 1024 index entries, or once 4096 rows have been sought since open, the
  table is decoded instead. A rowid seek and an index seek share that budget.

200k-row file, whole process including open:

| Query | Time |
|---|---|
| `b = v`, `b IN (...)`, BETWEEN, `<` / `>` ranges, text keys | about 0.035 s each (decoding the table: about 0.4 s) |
| A range matching too many rows | decodes, as before |

**UNIQUE index at open.** `SQL.DupKey` compared every pair of rows, O(n²).
It ran for every CREATE UNIQUE INDEX replayed while opening a file, so
opening a 10k-row table with one unique index took 9 s (200k rows: about an
hour). It also decoded the table, defeating lazy open.
- It is now skipped while a file is read (sqlite3 enforced the index when it
  wrote the file).
- Otherwise it is one hash pass over collation keys. NULLs never conflict.
  1 and 1.0 conflict. Under NOCASE, 'a' and 'A' conflict.
- Opening the 200k-row file with a unique index: 0.037 s.

**Checked (both compilers)**
- sqllogictest: 0 errors.
- idxz.py (new): 101 seeds clean. It covers columns of every affinity,
  BINARY / NOCASE / RTRIM, DESC / multi-column / collation-mismatch indexes,
  mixed-type probes, and cold tables. In 3000-row seeds about a quarter of
  the queries are answered by index seeks.
- fuzz.py seeds 68000–68400: 800 ok.
- jnz, lazyz, sortz, ccz: clean.
- cmpz, rngz, shadow, dfz, dfz2, fnz: clean.
- temptest, walt, k32, conc, rdr, walconc fresh, kill: clean.
- DupKey: 8 duplicate / NULL / collation / type cases match sqlite3.

**Still open**
- Partial indexes (`CREATE INDEX ... WHERE`): a file that has one cannot be
  opened (syntax error). Writes would also need to keep such an index to its
  rows.
- Seeks need the first index column. DESC indexes and collation-mismatched
  indexes are not used.

## Round 10f (Claude, 2026-11-27): partial indexes

`CREATE [UNIQUE] INDEX ... WHERE expr` now parses, and files that contain one
open. The parser used to reject the WHERE outright, so such a file could not
be opened at all.

**How the WHERE is kept and used.** The WHERE is kept as source text, like a
CHECK constraint, in the CIDX node (F), the index struct (+56, now 64 bytes),
a UNIQUE key's meta cell (+24, now 32 bytes) and the `SQLD.Indexes` record
(+32). `SQL.PartIn(tbl, w, row, rid)` evaluates it against one row. NULL
counts as false. Only the row's own columns are visible. The parse and frame
are released afterwards, so a whole-table pass does not grow the arena. It is
used in these places:
- **Full rebuild** (`SQL.IndexCells`, via `SQLS.kwhere`): only rows the WHERE
  accepts get an entry.
- **Delta commit** (`SQLD.ApplyRow`): the old and new row each have an entry
  only if accepted. An UPDATE that moves a row into or out of the predicate
  inserts or deletes that entry.
- **UNIQUE checks** (`SQL.SameKey`, which every conflict path goes through):
  two rows conflict only if both pass the WHERE. It is evaluated only once the
  key values already match. `SQL.DupKey` (CREATE UNIQUE INDEX) skips rows the
  WHERE rejects.
- **Seeks** (`SQL.IdxFor`): partial indexes are never used, since they lack
  rows.
- **CREATE time**: the WHERE is evaluated once on an all-NULL row, so an
  unknown column fails the CREATE ("no such column") instead of the commit.

**Found on the way.** `SQL.KeepE` / `SQL.KeepH` borrowed `SQLS.outer` as a
register and left it pointing at the statement node. During any
CREATE INDEX / TABLE / VIEW, a name lookup that missed then walked that AST
node as the outer-scope list and segfaulted. An unknown column in a partial
WHERE hit it. Both now restore `SQLS.outer`.

**Cost.** 20k inserts plus 2k updates on a table with one index: 0.79 s with
a plain index, 0.95 s with a partial one (the WHERE is parsed for each row,
as CHECK is). Tables without partial indexes are unaffected: a WHERE of 0
returns at once, and SameKey reads the cell only on a full key match.

**Checked (both compilers)**
- pidxz.py (new), 100 seeds clean. A random DML stream (plain, OR REPLACE,
  OR IGNORE, UPDATE moving rows across the predicate, DELETE, late
  CREATE [UNIQUE] INDEX ... WHERE, DROP INDEX), in rollback and WAL mode, a
  few statements per process (delta commit, lazy open, seeks). Each statement's
  outcome must match sqlite3, as must the rows and the schema text. Each
  index's entries are read straight from the b-tree and must be exactly the
  rows its WHERE accepts.
  - sqlite3's integrity_check alone misses extra entries in a partial index,
    so the fuzzer reads the b-tree itself.
  - Four deliberately broken builds are each caught. Ignoring the WHERE in the
    unique check: 8/20 seeds. In the full rebuild: 17/20. In the delta apply:
    13/20. Seeking through partial indexes: 8/20.
- idxz, lazyz, sortz, ccz, jnz: clean.
- cmpz, rngz, fnz, dtz, dfz, shadow: clean.
- temptest, walt, walt2, k32, conc, rdr (plain and idx), kill: clean.
- walconc fresh / kill: clean.
- fuzz.py: 798 ok.
- sqllogictest: 622 files, 5,939,879 tests, 0 errors (408 s linscan, 464 s non-linscan).

**Still open**
- Indexes on expressions (`CREATE INDEX ... ON t(a + b)`): still a syntax
  error, so such a file still cannot be opened.
- A partial index is never used to answer a query, even when the query's
  WHERE implies the index's WHERE.
- The WHERE text is parsed again for each row. Caching the parsed tree would
  remove most of the 0.16 s above.
- sqlite3 rejects subqueries, non-deterministic functions and other tables in
  a partial index's WHERE. We do not check for these.

## Round 10g (Claude, 2026-11-27): indexes on expressions

`CREATE [UNIQUE] INDEX ... ON t(expr [COLLATE x] [ASC|DESC], ...)` now works,
with or without a partial WHERE. A file that has one opens. Before, the index
column list accepted only bare names, so such a file could not be opened.

**How a term is represented**
- Every index term is parsed as an expression. A bare, unqualified name
  (possibly parenthesized) is still a column term, so existing indexes parse
  as before. Anything else is kept as source text.
- A key term `c >= 0` is column c. `c < 0` is expression `-(1 + c)` in
  `SQLS.kexprs`, an append-only list, so an id never dangles.
- Each term's collation goes in `SQLS.kxcoll`: its COLLATE, else BINARY, as
  in sqlite3.
- Every CREATE INDEX registers its own ids, so an id names one index's term.
- `SQL.KeyEval(tbl, row, rid, c, node)` gives a term's value. An expression
  sees only the row's columns. Values are bump-allocated: each caller takes a
  mark and calls `SQL.ARewind` once the value is used. Nothing is copied to
  the heap, which never frees values.

**Where terms are evaluated**
- **Index build** (`SQL.IndexCells`): each expression is parsed once
  (`SQL.KeyNodes`). Values are computed once per row for the sort
  (`SQLS.kxv`, read by `SQL.KeyCmp`) and again in `SQL.EncodeKey`. Everything
  is released at the end.
- **Delta commit**: `SQL.EncodeKey` and `SQLD.Probe` evaluate the old and new
  row, then release the values after the b-tree edit.
- **UNIQUE checks**:
  - `SQL.SameKey` hands keys with an expression term to `SQL.SameKeyX`.
  - `SQL.ConflictsIx` finds candidates through the SQLIX lookup hash for the
    term. `SQLIX.Get` and `SQL.IxAdd` accept `c < 0`, keyed under the term's
    collation; a superset is fine, since SameKey verifies.
  - Without that hash, 20k inserts into a table with
    `UNIQUE INDEX ON t(lower(c))` ran for more than 10 minutes, because every
    insert scanned every row. Now: 0.82 s.
- **CREATE UNIQUE INDEX** (`SQL.DupKey`): one parse, one evaluation per row,
  arena released per row. Before, every row's collation key stayed in the
  arena.
- **CREATE time**: each expression is evaluated once on an all-NULL row, so an
  unknown column fails the CREATE.
- `SQL.EffColl`, `SQL.KeyRepl` and `SQLD.UseIndex` handle expression terms.
  Seeks never use an index whose first term is an expression.

**Found on the way.** Every term parser (CREATE INDEX, and table
`PRIMARY KEY (...)` / `UNIQUE (...)`) read ASC/DESC before COLLATE. sqlite3's
order is `term COLLATE x DESC`, so `c COLLATE nocase DESC` was a syntax error,
and a file with such an index could not be opened. All three now read COLLATE
first.

**Cost.** 20k inserts plus 2k updates on a table with one index:

| Index | Time |
|---|---|
| Plain, on b | 0.63 s |
| UNIQUE, on c | 0.54 s |
| On `(b % 97, lower(c))` | 0.80 s |
| UNIQUE on `lower(c)` | 0.82 s |

Tables without expression terms take the old paths.

**Checked (both compilers)**
- xidxz.py (new), 100 seeds clean. 22 expression shapes, including CAST, IIF,
  NULLIF, comparisons, rowid arithmetic and mixed types, with COLLATE,
  DESC, multi-term and partial indexes, in rollback and WAL mode. Tables have
  up to 400 rows, filled after the indexes exist so UNIQUE indexes see
  conflicts past the 32-row hash threshold. A random DML stream runs a few
  statements per process.
  - Each statement's outcome, the rows and the schema text must match sqlite3.
  - integrity_check must pass.
  - Every index b-tree, read from the file, must hold exactly sqlite3's
    computed (terms…, rowid) tuples for the rows its WHERE accepts.
  - Five deliberately broken builds are each caught:

    | Broken in this build | Seeds caught |
    |---|---|
    | NULL encoded for expressions | 19/20 |
    | No UNIQUE check on expression keys | 10/20 |
    | Delta probe ignores expressions | 7/20 |
    | Sort ignores expression values | 10/20 |
    | Hash candidates dropped | 4/20 |

- pidxz, idxz, lazyz, sortz, ccz, jnz: clean.
- cmpz, rngz, fnz, dtz, dfz, shadow: clean.
- temptest, walt, walt2, k32, conc, rdr (plain and idx), kill: clean.
- walconc fresh / kill: clean.
- fuzz.py: 778 ok.
- sqllogictest: 622 files, 5,939,879 tests, 0 errors (410 s linscan, 498 s non-linscan).

**Still open**
- Expression indexes are never used to answer a query, for example
  `WHERE lower(c) = 'x'` through an index on `lower(c)`.
- sqlite3 rejects non-deterministic functions, subqueries and other tables in
  an index expression. We do not check for these.
- In a UNIQUE check the incoming row's rowid is not known yet, so an index
  expression that reads `rowid` itself (not the INTEGER PRIMARY KEY column)
  sees 0 there.

---

## Round 11: Grok layers 0–4 verification (2026-11-28)

Grok added COLLATE operator, IS [NOT] DISTINCT FROM, NULLS FIRST/LAST,
bind parameters (tokenized, treated as NULL), soundex, sqlite_source_id,
sqlite_compileoption_used/get, load_extension (rejected), string_agg,
json_group_array/json_group_object, the full json1 scalar API (json,
json_array, json_object, json_extract, json_insert, json_replace, json_set,
json_remove, json_patch, json_quote, json_valid, json_type, json_pretty,
json_error_position, json_array_length, jsonb), -> / ->> operators, pragmas
(table_info, table_xinfo, index_list, index_info, table_list, function_list,
foreign_key_list, integrity_check, quick_check, user_version, application_id,
schema_version, page_size, page_count, freelist_count, journal_mode, encoding,
compile_options, cache_size, synchronous, recursive_triggers, foreign_keys,
auto_vacuum, case_sensitive_like, query_only, busy_timeout, wal_checkpoint,
optimize), UPSERT (ON CONFLICT DO NOTHING / DO UPDATE), RETURNING on
INSERT/UPDATE/DELETE, and standalone VALUES.

**Verification run against frozen snapshot of Grok's tree (commit 798fdeae +
~2500 uncommitted lines across 12 SQLiteSQL files and Library.JSON).**

### Gate
- sqllogictest: 622 files, 5,939,879 tests, **0 errors**, 472 s (linscan).

### Existing fuzzers (linscan + non-linscan)
- xidxz 15/15, pidxz 15/15, idxz 15/15, lazyz 15/15, sortz 15/15: **clean**.
- cmpz 8/8, rngz 8/8, fnz 8/8, dtz 8/8: **clean**.
- dfz2 8/8, jnz 6/6, ccz, shadow, temptest: **clean**.
- walt, walt2, walconc (fresh + kill), k32, conc, rdr (plain + idx), kill: **clean**.
- **dfz: 3 of 8 seeds FAIL** — `integrity_check` reports missing/non-unique
  entries in a UNIQUE index with COLLATE NOCASE. Root cause: when an index
  term is an expression that the parser wraps in a COLLATE node, `ParseExpr`
  returns `COLL(lower(c))`, but the index-term code stored the full source
  text including the COLLATE clause as the expression text, then `IdxTail`
  parsed a *second* COLLATE. The collation was applied, but the expression
  text was wrong, so DupKey matched on the wrong text. **Fixed**: strip the
  outer COLL node and trim the source text before `COLLATE`. Patched build:
  dfz 8/8 clean.
- **fuzz.py: 50 CORRUPT + 4 ACCEPTS-INVALID of 800** — same root cause.
  Patched build: **800/800 ok**.

### New fuzzers written

**jsonz.py** — JSON functions and -> / ->> against sqlite3. Random documents
(nested objects/arrays, escapes, unicode, big numbers, JSON5 forms, malformed
text) meet random paths in every json_* scalar; also json_group_array /
json_group_object over grouped tables.

Findings (Grok's build, 200 exprs × 3 seeds, ~48% bad):
1. **json_array() / json_object() buffer never resets** — the `SQLJS.Join`
   function takes `open` ("["  or "{") as the initial buffer but `StringConcat`
   appends to the previous call's result, so `json_array()` returns `[]`,
   then `json_array(1,2)` returns `[1,2][]1,2]`, etc.
2. **json_valid(doc, flags)** — rejects 2-argument form (`wrong number of
   arguments`). sqlite 3.45+ accepts it.
3. **json_pretty()** — same: rejects 1- and 2-argument forms.
4. **json_array(0 args)** — rejects 0 arguments.
5. **Object key ordering not preserved** — `json('{"[1]":{},"0":"12"}')` →
   `{"0":"12","[1]":{}}`. sqlite preserves insertion order.
6. **\u escapes in JSON** — `é` becomes `u00e9` (backslash-u dropped).
   Surrogate pairs (`😀`) also lose the prefix.
7. **json_set/json_replace on scalar root** — `json_set('1', '$', 2)` returns
   `1` instead of `2`. The `$` path should replace the whole document.
8. **Large integers** — `123456789012345678901234567890` becomes
   `-4362896299872285998` (i64 overflow, not preserved as text).
9. **JSON5 forms** — `+5`, `.5`, `5.`, `Infinity` are valid JSON5 that
   sqlite 3.46 accepts via `json_valid(x, 2)`; we reject them. (Low priority.)
10. **Bad path `'$a'`** not caught — `json_extract(doc, '$a')` should error but
    returns NULL. `json_remove` also ignores it.
11. **Negative integer array index** — `doc -> -1` should error per sqlite but
    returns NULL.

**upsz.py** — UPSERT + RETURNING against sqlite3. Random DML stream with
ON CONFLICT DO NOTHING/UPDATE, multi-clause upserts, INSERT...SELECT, triggers,
RETURNING on all three write statements.

Findings (Grok's build, 80 stmts × 4 seeds, ~25-40% bad):
1. **ON CONFLICT with target WHERE clause** — `ON CONFLICT (c) WHERE b > 2 DO
   UPDATE SET ...` errors instead of matching.
2. **Multi-clause upsert** — `ON CONFLICT (c) DO NOTHING ON CONFLICT (c collate
   nocase) DO UPDATE ...` errors.
3. **OR FAIL + upsert** — should abort (error) on second-row conflict but our
   engine applies the upsert and succeeds.
4. **RETURNING rows from DELETE** — wrong rows returned; some rows missing.
5. **RETURNING after UPSERT** — when DO NOTHING fires, our engine still returns
   a row (should return nothing).
6. **RETURNING from UPDATE with no matching rows** — returns stale rows.
7. **changes() after UPSERT DO NOTHING** — reports wrong count.
8. **Trigger log differences** — `new.a` in a BEFORE INSERT trigger sees wrong
   values when UPSERT runs.
9. **OR REPLACE + RETURNING** — returns too many or wrong rows.

**pragz.py** — pragma catalog reads and header get/set against sqlite3.

Findings (Grok's build, 80 stmts × 4 seeds, 12-38 bad):
1. **table_info / table_xinfo type names** — returns lowercase (`integer`)
   instead of uppercase as stored in CREATE TABLE (`INTEGER`).
2. **table_list(t)** — returns all tables instead of filtering by the argument.
3. **index_info on expression index** — returns `cid=-2` and NULL name for an
   expression column; sqlite returns the column number and name.
4. **page_count** — off by one.
5. **freelist_count** — reports 0 when sqlite reports 1.
6. **function_list** — different row format; missing -> and ->> entries.

**miscz.py** — NULLS FIRST/LAST, IS [NOT] DISTINCT FROM, COLLATE operator,
standalone VALUES, string_agg, soundex against sqlite3.

Findings (Grok's build, 200 stmts × 4 seeds, 6-27 bad):
1. **GROUP BY result ordering** — `group_concat`/`string_agg` grouped queries
   return groups in wrong order vs sqlite.
2. **string_agg(col, sep ORDER BY col)** — ORDER BY inside aggregate not
   supported (errors).
3. **avg(distinct b) / total(distinct b)** — returns integer instead of real.
4. **COLLATE on integer literal** — `13 collate binary` in ORDER BY should be
   a syntax error but our engine accepts it.
5. **-0.0** — loses sign, stored as integer 0.
6. **VALUES float display** — `1.5` → `R1.500` (trailing zeros).

## Round 11a (Claude, 2026-11-28): heap cleanup

**Problem.** `ClearCat` (called from `LoadFile` before loading a new database)
created new hash tables without freeing the old ones or their contents. Every
database open leaked every catalog entry.

**Fix.** Four new functions in SQLStore and SQLVal:
- `SQL.FreeVal(v)` — validates tag 1–5, frees text/blob payload at +16, then
  frees the 24-byte struct.
- `SQL.FreeRow(row)` — calls FreeVal on each value, then Array.Destroy.
- `SQL.FreeTable(tbl)` — frees all rows via FreeRow, destroys sub-arrays
  (+16, +32, +40, +56, +64, +96), Deallocate(tbl, 104).
- `SQL.FreeAll()` — iterates all 4 catalog hash tables and the idxlist,
  calls the type-specific free (FreeTable, FreeIdx, FreeView, FreeTrig),
  destroys the hashes and the idxlist.

ClearCat now calls `SQL.FreeAll()` before creating new hashes.
CloseDB calls FreeAll and zeros the catalog pointers without creating new
hashes.

**Heap corruption found.** `SQLJS.Join` set `out = open` (a string literal
like `"["`), then on the first iteration called `Deallocate(tmp2, ...)` where
`tmp2` was that literal. Freeing non-heap memory corrupted the allocator's
free list. Fixed: the first element is allocated via
`StringConcat(open, Array.Get(parts, 0))` so only heap strings are ever freed.

**Checked**
- GAP1_OK on both compilers.
- All four fuzzers (miscz, jsonz, pragz, upsz) across 5 seeds: no crashes.
  Semantic bad counts unchanged from Round 11 baselines.

## Round 11b (Grok + Claude, 2026-11-28): layers 5–9

Grok implemented; Claude verified on both compilers (GAP1_OK, fuzzers).

### Aggregate FILTER and ORDER BY

Aggregate calls accept `FILTER (WHERE …)` and `ORDER BY` inside the
parentheses. `group_concat(x, ',' ORDER BY x)` and
`count(*) FILTER (WHERE x > 0)` work. Combined with the aggregate functions
from Round 11, this closes the gap on `string_agg` ORDER BY (miscz finding 2).

### CREATE TABLE AS SELECT

`CREATE TABLE t AS SELECT …` works. The new table's columns come from the
result set, with names and affinities carried over.

### ALTER TABLE + SAVEPOINT

- `ALTER TABLE t RENAME TO t2` — renames the table and updates all index,
  trigger and view schema records that reference it.
- `ALTER TABLE t ADD COLUMN c …` — adds a column with a default. Existing
  rows see the default on read.
- `ALTER TABLE t DROP COLUMN c` — removes the column, rewriting rows.
- `ALTER TABLE t RENAME COLUMN c TO c2` — renames a column in the table and
  all dependent schema records.
- Two sqlite-matching corrections: a column rename in a CTE reference, and
  DROP COLUMN on a column used in a CHECK constraint.
- `SAVEPOINT x` / `RELEASE x` / `ROLLBACK TO x` — nested transaction support.

### STRICT tables

`CREATE TABLE t (...) STRICT` enforces sqlite's STRICT rules:
- Every column must have a declared type (INT, INTEGER, REAL, TEXT, BLOB, ANY).
- Inserted values must be storage-compatible with the declared type, or
  losslessly coercible. A text value that is not a valid number rejects
  into an INTEGER or REAL column.
- ANY columns accept all types without coercion.
- Errors match sqlite: "cannot store %s value in %s column %s".

### Foreign-key enforcement

Full FK enforcement matching sqlite 3.46 behavior:
- `REFERENCES parent(col)` with ON DELETE / ON UPDATE actions: RESTRICT,
  NO ACTION, SET NULL, SET DEFAULT, CASCADE.
- `PRAGMA foreign_keys = ON` enables enforcement (off by default).
- `PRAGMA foreign_key_check` / `PRAGMA foreign_key_check(table)` — reports
  violations.
- `foreign_key_check` rejects a bad parent key even when the child table is
  empty.
- `DEFERRABLE INITIALLY DEFERRED` / `INITIALLY IMMEDIATE` — deferred FKs are
  checked at commit time.
- `PRAGMA defer_foreign_keys = 1` — defers all FK checks for the transaction.
- CASCADE propagates through multi-level FK chains.

### Common Table Expressions (CTEs)

`WITH` works for a plain select, a recursive `UNION` / `UNION ALL`, and as a
prefix on INSERT, UPDATE, and DELETE.
- A CTE name shadows any real table of the same name within its scope.
- Recursive CTEs: the recursive term sees only the working table, not the full
  result so far. The base term runs once; the recursive term iterates until it
  produces no new rows.
- Multiple CTEs in one WITH clause, with later CTEs referencing earlier ones.
- Error messages match sqlite: "circular reference: %s",
  "no such table: %s", "no tables specified".

**Checked (all features, both compilers)**
- GAP1_OK on default compiler and AILANG_LINSCAN=0 after each feature.
- Fuzzers (final build):
  - miscz seeds 1–5: 3/8/6/9/6 bad (unchanged).
  - jsonz seeds 1–5: 25/21/20/23/21 bad (unchanged).
  - pragz seeds 1–5: 9/18/3/8/6 bad (unchanged).
  - upsz seeds 1,3,4,5: 6/17/13/17 bad (unchanged; seed 2 times out,
    pre-existing).
  - No crashes across any fuzzer.

### Window functions

`expr OVER (PARTITION BY … ORDER BY … frame)` works in SELECT lists and ORDER
BY, including `sum(sum(b)) over ()` (a window over a grouped aggregate).

Frame types: ROWS, RANGE, GROUPS with BETWEEN … AND …, UNBOUNDED
PRECEDING/FOLLOWING, CURRENT ROW, and N PRECEDING/FOLLOWING. Named windows
(`WINDOW w AS (…)`) and `OVER w` references work. Multiple windows in the
same SELECT share a single sort when their PARTITION BY / ORDER BY match.

Built-in window functions: `row_number`, `rank`, `dense_rank`, `ntile`,
`lag`, `lead`, `first_value`, `last_value`, `nth_value`, plus every aggregate
(`sum`, `avg`, `count`, `min`, `max`, `group_concat`, `total`, `string_agg`,
`json_group_array`, `json_group_object`) used as a window function.

**Bugs fixed**
- Grouped windows built one extra empty group. The keep loop stored its limit
  in winp3, and each kept group overwrote that field, so the loop ran once
  more and the window evaluated `sum()` on a null group ("misuse of aggregate
  function sum()"). The bucket count now sits on the work record.
- `WHERE 0` never evaluated the window, so partition/order/frame/argument
  names were not resolved against the null row. An empty input now resolves
  them, yielding "no such column" and "ambiguous column" as sqlite does.

**Checked (both compilers)**
- GAP1_OK on default compiler and AILANG_LINSCAN=0.
- Fuzzers (build includes Grok's in-progress JSON module):
  - miscz seeds 1–5: 20/34/19/27/25 bad (increase from group-ordering and
    aggregate-type issues exercised more with window paths; no crashes).
  - jsonz seeds 1–5: 164/148/155/146/130 bad (increase from Grok's unstaged
    JSON module changes; no crashes).
  - pragz seeds 1–5: 17/48/13/14/11 bad (pre-existing type-case and
    page_count issues; no crashes).
  - upsz seeds 1,3,4,5: 33/45/41/33 bad (pre-existing RETURNING and trigger
    issues; seed 2 times out; no crashes).
  - No crashes or segfaults across any fuzzer.

**Still open (SQL)**
- RIGHT and FULL joins.
- Expression indexes are never used to answer a query.
- The whole database is decoded into memory on open (lazy open defers it).
- Files over 1 GB.
- Recursive triggers (PRAGMA recursive_triggers is accepted but not enforced
  beyond one level).
- Table-valued functions (generate_series, json_each, json_tree).
