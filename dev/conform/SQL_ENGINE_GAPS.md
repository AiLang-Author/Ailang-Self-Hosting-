# SQLite engine plan (2026-12-05)

Oracle: Python sqlite3 3.46.1, `isolation_level=None`, `cached_statements=0`.
The host `sqlite3` CLI does not run. A slice is done when it matches that
oracle on the cases it owns, on both allocators (`./ailang.x` and
`AILANG_LINSCAN=0`), prints `GAP1_OK`, and is committed. Nothing in this
file is committed. Do not commit until asked. Do not stage
`Library.SQLSelect.ailang` or `Library.SQLExplain.ailang` with other files
unless asked.

The November 2026 review rounds are closed. Do not re-open them. Their
behavior is the Done list. Git has the old writeups.

## Done — do not rebuild

These match gap1 on both allocators. Rebuild one only when a new test fails.

- [x] File format: header, table and index b-trees, records, overflow, freelist, page sizes 512–65536, `sqlite_schema` on page 1. Autoindexes follow constraint order. `integrity_check` round-trips with Python sqlite3.
- [x] Rollback journal and crash recovery (`kill -9`, then `integrity_check`). WAL read and checkpoint exist. Turning `journal_mode=wal` does not make writes use WAL (layer 15).
- [x] `BEGIN` / `COMMIT` / `ROLLBACK`, savepoints, statement undo across every table the statement writes.
- [x] WITHOUT ROWID, UTF-16 on disk, `auto_vacuum` header and pointer maps, the pending-byte page at offset `1<<30` (the test does not grow a file to 1GB).
- [x] `user_version` and `application_id` survive a file insert and reopen. `user_version` stays 7 after the hook test. Do not bump it.
- [x] CREATE text for tables, indexes, views, and triggers is stored as written. A table PRIMARY KEY is indexed in constraint order.
- [x] COLLATE NOCASE / RTRIM / BINARY, DEFAULT, VIRTUAL generated columns, CHECK, UNIQUE ON CONFLICT, quoted names, `RAISE`.
- [x] UPSERT, RETURNING, VALUES, RIGHT / FULL OUTER join results, UPDATE FROM, tuple SET, LIMIT / ORDER BY on UPDATE and DELETE, CREATE TABLE AS SELECT.
- [x] Aggregate `FILTER` / `ORDER BY`. Savepoints. ALTER TABLE. STRICT. Foreign keys. CTEs except writable ones. Windows: `ROWS` / `RANGE` with `row_number`, `rank`, `dense_rank`.
- [x] TVFs `generate_series`, `json_each`, `json_tree` (not virtual-table modules). `REGEXP` / `MATCH` parse to calls and then fail. No matcher yet (layer 13).
- [x] ATTACH of an in-memory schema. VACUUM bumps the cookie and does not write `VACUUM INTO` a file. ANALYZE writes `sqlite_stat1`. The planner reads those rows when both candidate indexes have one (`G1.IxLike`). This host has no STAT4. Do not invent STAT4.
- [x] EXPLAIN QUERY PLAN describes this executor. Opcode programs that exist: literal SELECT / VALUES, one-column `SELECT *` with no WHERE, one equality `SeekGE` / `IdxGT`, one-integer INSERT, bare DELETE. Do not invent opcodes, p1–p5, root pages, p5 flags, or `DeferredSeek`.
- [x] Prepare / bind, busy timeout (default 5000), two connections, update / commit / rollback / authorize hooks for the wired actions.
- [x] Pragmas listed under layer 13 as in. `compile_options` is `THREADSAFE=0`.
- [x] Equality `SEARCH` on a leading index column or integer primary key (`6c267616`).
- [x] Leading range `SEARCH`, `ORDER BY` elimination, no-WHERE scan of the first one-column ascending index, LEFT JOIN seek of one base table on a one-column index equality (2026-12-02, `GAP1_OK`).
- [x] `IS NULL` on a leading index column of a rowid table (2026-12-03, `G1.IxNull`, both allocators, `GAP1_OK`). UPSERT seed 197 was bad 0. The other 399 seeds were not rerun.
- [x] `total()` real printer (2026-12-03, `G1.TotTxt`, both allocators). `slt_lang_aggfunc.test` was not rerun. Do not change `ParseReal`, `FormatR`, or `IntText` to chase that decimal.
- [x] JSON value model and the four seed-1 mismatches (2026-12-03, `G1.JsonVal`, both allocators). jsonz seed 1 with 40 expressions was bad 0. That sample is not the fuzzer gate. See the JSON lock below.
- [x] `UPDATE` and `DELETE` `SEARCH` for equality, a leading range, and an integer primary key (2026-12-04, `GAP1_OK`, `G1.IxEq`, `G1.IxRg`, `G1.IxWalk`). `WITHOUT ROWID` stays a scan.
- [x] Value-list `IN` and a same-column `OR` (2026-12-04, `GAP1_OK`, `G1.IxIn`, `G1.IxWalk`). One `SEARCH` with `(col=?)`, or `INTEGER PRIMARY KEY (rowid=?)` when the column or the `rowid` name is the integer primary key. `+a`, mixed-column `OR`, `NOT IN`, `IN ()`, `IN (select …)`, `IN tablename`, and `a > (select 1)` stay `SCAN`.
- [x] Indexed leaf edit when the page image is live (probed 2026-12-03, `integrity_check` ok). `ApplyDelta` still rebuilds for WAL, autovacuum, reserved bytes, WITHOUT ROWID, a dead page image, a large touch log, or a failed b-tree edit.
- [x] `CREATE VIRTUAL TABLE` parses and fails `no such module: NAME`. A virtual table loaded from a file stays a rootpage-0 shell.

## Results (2026-12-03)

Reported against the working tree. The full sqllogictest gate was not rerun.
Do not change the JSON row until the fuzzer gate is rerun. Seed 1 with 40
expressions being bad 0 does not change it.

| Suite | Before | Now |
| --- | --- | --- |
| sqllogictest (622 files) | 15 crashing files, 1 error | 15 files pass with 0 errors; full gate not rerun |
| UPSERT fuzzer (400 seeds) | 63 failing | seed 197 passes (120 statements, bad 0); the other 399 were not rerun |
| pragma fuzzer | every seed failing | 0 failures (seeds 1, 2, 7 checked) |
| JSON fuzzer | crashed on 6 of 15 seeds | no crashes; about 80–95 mismatches per seed |
| Joins, WAL, other fuzzers | — | all pass |

Last locks, both allocators, `GAP1_OK`: inner and comma one-column index
seeks, and `USE TEMP B-TREE FOR GROUP BY` / `FOR DISTINCT` (`G1.IxGrp`,
2026-12-05). `/tmp/sql_gap1_join.x` 2231694 bytes, `AILANG_LINSCAN=0`
`/tmp/sql_gap1_join0.x` 2280846 bytes. Not committed. `LIKE` / `GLOB`
prefix bounds, skip-scan, and `sqlite_stat1` choice (`G1.IxLike`,
`/tmp/sql_gap1_like.x` 2209389, `/tmp/sql_gap1_like0.x` 2262637) are also
uncommitted. Composite `ORDER BY`
(`G1.IxComp`, `/tmp/sql_gap1_ordc.x` 2168457,
`/tmp/sql_gap1_ordc0.x` 2217609) is also uncommitted. `DESC` is `829e86de`.
The collation prefix is `c8f8132e`. These include the earlier locks,
including partial and expression indexes, `IS NOT NULL` / two-column `IS`
/ `IS (select …)`, value-list `IN` / same-column `OR`, `UPDATE` / `DELETE`
`SEARCH`, and the cursor walk. The jsonz sample used `/tmp/sql_file_run.x`
(1672153 bytes). `AILANG_LINSCAN=0` `sql_file_run` was not rebuilt.

## Next

A one-column `RIGHT` or `FULL` seek prints `SEARCH`, then `RIGHT-JOIN`,
then a `SCAN` of the unmatched right rows. A composite-only index,
WITHOUT ROWID, an integer primary key on the right, and a join nested
on the right stay `SCAN`. Join order that moves an indexed table ahead
of the written first table is still open. Then `REINDEX`, then the rest
of the open boxes, in layer order.
A later layer can start when its inputs exist. `DROP` of `sqlite_master`
and `ALTER` of an existing `sqlite_stat1` now use the sqlite messages, and
`Exec` of `select 1 select 2` is `near "select": syntax error`
(2026-12-05, both allocators, not committed). Prepare still says `syntax`.
The short `no such table` stays.

## Open

### Layer 10 — planner, cursors, indexed writes

- [x] Equality, leading range, the `ORDER BY` cases above, the no-WHERE one-column index scan, the one-table LEFT JOIN seek, `IS NULL` on a leading rowid-table index column.
- [x] Cursor walk of the committed index b-tree (2026-12-04, `GAP1_OK`). A decoded table's point lookup walks that index instead of hashing every row. A range is returned in index order. A pending change still uses the row store. On 100k rows, three lookups after a full decode added about 10ms. 1M rows were not timed.
- [x] `UPDATE` and `DELETE` `SEARCH` (2026-12-04, `GAP1_OK`). No `FROM`, no `LIMIT` / `ORDER BY`, and no trigger on the target table: the statement visits the equality, range, or integer-primary-key rows, and the plan prints that same `SEARCH` phrase. Rowids are taken before the first write. `UPDATE` still runs through `DoUpdate`. Bare `DELETE` is the only delete opcode program. `UPDATE FROM`, `LIMIT` / `ORDER BY`, a trigger on the target, unary plus, an unproved partial, and `WITHOUT ROWID` stay `SCAN`. A `WITHOUT ROWID` seek is its own later slice.
- [x] Value-list `IN` and a same-column `OR` of equalities and value-list `IN`s (2026-12-04, `GAP1_OK`, `G1.IxIn`). The plan is one `SEARCH` with the same equality text, including `(a = 1 or a = 2) and b = 2`. `rowid IN` and an integer primary key column use `INTEGER PRIMARY KEY (rowid=?)`. Empty `IN`, `NOT IN`, `IN` of a column, `IN (select …)`, `IN tablename`, `+a`, a mixed-column `OR`, a range inside `OR`, and `a = 1 or a = 2 and b = 2` stay `SCAN`. `a > (select 1)` stays `SCAN`. `a = (select 1)` on `rng` is the one `SEARCH` line the numeric probe already produced, with no `SCALAR SUBQUERY` row. No `MULTI-INDEX OR`.
- [x] `IS NOT NULL`, two-column `IS`, and `IS (select …)` (2026-12-04, `GAP1_OK`, `G1.IxIs`). A covering `IS NOT NULL`, an `ORDER BY` of that column, and `UPDATE` / `DELETE` search `(col>?)`. A non-covering select with no such `ORDER BY` stays `SCAN`. `NOT (col IS NULL)` is the same shape. `col IS expr` and `expr IS col`, including `IS (select …)`, are one `SEARCH` line `(col=?)`. A NULL probe visits the NULL rows and still prints that line. An integer primary key prints `INTEGER PRIMARY KEY (rowid=?)`. `WITHOUT ROWID` prints `PRIMARY KEY`. `star=1` DML prints `USING INDEX`, where sqlite printed `COVERING`. Two-column `IS` / `IS NOT` stay `SCAN` and keep the NULL-safe truth table. `IS NOT` of a value, `IS NOT (select …)`, `+col`, an `OR` of `IS`, an unproved partial, a `DESC` index, a text column `IS (select …)`, and `IS NULL` explains stay `SCAN`. No `SCALAR SUBQUERY` row.
- [x] Partial indexes and expression indexes in the planner (2026-12-04, `GAP1_OK`, `G1.IxPart`). A partial is used only when every AND-term of its WHERE is implied: identical trees, either side of an index OR, or `IS NOT NULL` via a not-null proof. `a = 5` does not imply `a > 0`, and `a > 1` does not imply `a > 0`. `NOT a IS NULL` does not prove `a IS NOT NULL`. A proved partial with a leading constraint prints `SEARCH` and that constraint. A proved partial with no key constraint prints `SCAN t USING INDEX name` with no parentheses, in index order, NULLs first. The later usable non-DESC partial wins. An expression key prints the literal `<expr>`, then `=?` or `>?` / `<?`. Operand order matters (`1+a` does not match `a+1`). Function names are case-insensitive. Expression indexes stayed non-covering. A leading DESC expression and a non-default expression collation are not offered. `star=1` DML prints `USING INDEX` when the index is not covering. That slice did not read `sqlite_stat1`.
- [x] A collation mismatch stops the prefix. Plan the matching prefix (2026-12-04, `GAP1_OK`, `G1.IxColl`). Comparison collation is the explicit `COLLATE` on the left, else the explicit `COLLATE` on the right, else the column's collation. A column's own collation is not an explicit `COLLATE`. The seek path uses that explicit pair only, because name lookup has no scope while a seek is chosen. `c = 'a'` does not use an index on `c COLLATE NOCASE`. `c = 'a' COLLATE NOCASE` does, and so does a column declared `COLLATE NOCASE` whose index inherits it. An explicit `BINARY` on a `NOCASE` column scans. Two indexes that differ only by collation: the matching one is chosen. A range searches only when every bound's collation matches the index term. A mixed `BETWEEN` scans. `c COLLATE NOCASE BETWEEN 'a' AND 'b'` searches `(c>? AND c<?)` in index order. A same-column `OR` of two `NOCASE` equalities on a `BINARY` column stays `SCAN`, with no `MULTI-INDEX OR` text, and the filter still returns every match. `IS NOT NULL` searches only when the index term collation equals the column collation and no range on that column uses a different collation. `ORDER BY c COLLATE …` still sorts. A partial whose WHERE is not proved, an expression key with a non-default collation, and `LIKE` prefix bounds stay out. The backward scan is the next item. `star=1` DML prints `USING INDEX`. Composite equality visit order stays rowid order.
- [x] Backward index scan, so `DESC` can skip the sort (2026-12-04, `GAP1_OK`, `G1.IxDesc`, `829e86de`). An ascending one-column index walked for `ORDER BY col DESC` is a full reverse: ties flip and NULLs are last, and the plan names the first such index. A `DESC` index keeps rowid order inside each key and puts NULLs last; `ORDER BY` ASC on that index reverses that list. Equality does not reverse. An integer primary key and a WITHOUT ROWID leading key reverse the scan and stay a plain `SCAN`. A range on a `DESC` lead stays `SEARCH` and the visit order matches it. `NULLS`, `COLLATE`, an output alias, a second column, two predicates, and `IS NOT NULL` stay a sort. That slice does not print `USE TEMP B-TREE FOR LAST TERM`.
- [x] A longer composite index used for a shorter `ORDER BY` (2026-12-04, `GAP1_OK`, `G1.IxComp`). No WHERE. The key has at least two columns, every term ASC, no partial, no expression key, and any explicit collation equals the column collation. A one-column index or an integer primary key that already satisfies the order keeps that path, including rowid ties on the one-column index. Otherwise the longest `ORDER BY` prefix wins, then a covering index, then the later index. A full prefix match scans that index and skips the sort. Exactly one unmatched trailing term scans the index and prints `USE TEMP B-TREE FOR LAST TERM OF ORDER BY`. Covering counts every selected column and every `ORDER BY` column, or `rowid`. `star=1` DML stays `USING INDEX`. Still out: a WHERE plus this order, one-column `LAST TERM`, `LAST 2 TERMS`, a `DESC` key, and a covering scan when `ORDER BY` is not a prefix. Composite equality stays rowid order. WHERE plus a composite `ORDER BY` still visits by the leading column, then rowid.
- [x] `LIKE` / `GLOB` prefix bounds, skip-scan, and `sqlite_stat1` index choice (2026-12-05, `GAP1_OK`, `G1.IxLike`, both allocators). A prefix is always a range `(col>? AND col<?)`, never an equality. Prefix bytes are not case-folded. The residual matcher stays. An empty prefix, a leading wildcard, `NOT`, a parameter, a non-literal, an escape that is not one literal character, a non-TEXT affinity, and an explicit `COLLATE` on either side do not seek. A last prefix byte of `0xFF` would be a lower bound only; that literal was not probed. `GLOB` is `BINARY`. `LIKE` with `case_sensitive_like` on is `BINARY`; off is `NOCASE`. The seek matches the index collation. A `BINARY` column's default `LIKE`, a leading-wildcard `LIKE`, and `NOT LIKE` stay a plain `SCAN` in rowid order. `GLOB` on that column searches. A `NOCASE` column's default `LIKE` searches; its `GLOB` and its case-sensitive `LIKE` stay a plain `SCAN`. Two indexes on one text column: default `LIKE` uses the `NOCASE` index, and `GLOB` or case-sensitive `LIKE` uses the `BINARY` index. An integer column stays `SCAN`. A `DESC` lead is not used for `LIKE` or `GLOB`. `glob()` and `like()` follow the same rule. `G1.IxLike` restores `case_sensitive_like=off`. Skip-scan needs a stat row, an ASC key of at least two real columns, no partial, index collation equal to the column collation, and each skipped column's stat at least 18. The plan is `SEARCH t USING INDEX name (ANY(a) AND b=?)`, or `ANY(a) AND ANY(b) AND c=?` when two columns are skipped, and `COVERING` when every selected column is in the key. Visit order is index order, NULLs first, then rowid. A repeat count of 17 stays a plain `SCAN` in rowid order. A leading equality is not a skip, so composite equality stays rowid order. With no stat row the old later-index rule stays, so unanalyzed `ixq` and `pxu` stay `SCAN`. When both class-1 indexes have a stat row, a non-skip beats a skip, then the smaller equality estimate wins, then fewer unused key columns; an equal cost still lets the later index win. Before `ANALYZE`, `su` uses `sub` and `sk` uses `skab`. After it, `su` uses `sua`, `se` keeps the later `seb`, `sk` uses `ska` for `a = 1` and `skab` for `a = 1 and b = 1`. `ss` where `b = 1` returns `I1,I101`. `s17` stays `SCAN` and returns `I101,I1`. A `TEMP` `sqlite_stat1` hides the main table; the planner resolves that the way `ANALYZE` does, and the test reads `main.sqlite_stat1`. File-path skip was not probed and stays a scan. No `MULTI-INDEX OR`, `BLOOM FILTER`, or `STAT4`. `user_version` stays 7.
- [x] Inner and comma one-column index seeks, and `USE TEMP B-TREE FOR GROUP BY` / `FOR DISTINCT` (2026-12-05, `GAP1_OK`, `G1.IxGrp`, both allocators). A later inner or comma table seeks a one-column ascending index when the other side is already bound. The plan is `SEARCH t USING [COVERING] INDEX name (col=?)` with no `LEFT-JOIN` suffix. The first table stays a scan, so `jnr join jnl` stays `SCAN jnr` then `SCAN jnl`. `RIGHT`, `FULL`, a nested join, a missing index, a composite-only index, WITHOUT ROWID, and an integer primary key stay `SCAN`. Visit order of the seek is rowid order. A `GROUP BY` prints `USE TEMP B-TREE FOR GROUP BY` and sorts NULL first. A `DISTINCT` prints `USE TEMP B-TREE FOR DISTINCT` and keeps first-seen order. When that `ORDER BY` is the same plain columns, the `ORDER BY` line is not printed. A covering index that could replace the b-tree still prints the line, because this executor still sorts.
- [x] One-column `RIGHT` and `FULL` seeks (2026-12-05, `GAP1_OK`, `G1.IxRight`, both allocators, not committed). The right side seeks `SEARCH t USING INDEX name (col=?)`. `RIGHT` has no `LEFT-JOIN` suffix and is not covering. `FULL` keeps `LEFT-JOIN` and is not covering. Then `RIGHT-JOIN` and `SCAN` of the unmatched right rows. `jnl right join jnr` rows stay `I2|I20|I2,I2|I20|I2,N|N|I4`. `jnl full join jnr` rows stay `I1|I10|N,I2|I20|I2,I2|I20|I2,I3|I30|N,N|I5|N,N|N|I4`. An `OR`, a composite-only index, a missing index, and an integer primary key stay `SCAN` with no `RIGHT-JOIN` line.
- [ ] Join order that uses indexes. `select * from jnr join jnl on jnl.a = jnr.a` stays `SCAN jnr` then `SCAN jnl` with rows `I2|I2|I20,I2|I2|I20`. Composite-only, `WITHOUT ROWID`, an integer primary key on the right, and a parenthesized join on the right now seek (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). `jnc` LEFT is `SEARCH jnc USING COVERING INDEX jnc_ab (a=?) LEFT-JOIN`. RIGHT is `USING INDEX` and then `RIGHT-JOIN`. `jni` is `SEARCH jni USING INTEGER PRIMARY KEY (rowid=?)`. `wr` is `SEARCH wr USING PRIMARY KEY (a=?)`, and two equalities print `(a=? AND b=?)`. A non-leading `wr` column stays `SCAN`. `jnx` stays `SCAN`. No `BLOOM FILTER`, `AUTOMATIC COVERING INDEX`, or `MATERIALIZE`.
- [x] `REINDEX` rebuilds the named index, the indexes of a named table, or every index whose effective collation is a built-in collation name (2026-12-05, `GAP1_OK`, both allocators, then full `sql_gap1`, not committed). A missing name is `no such index`. A view name succeeds and does not rebuild. On an autocommit file database the rows are read, the index root is cleared, and the rows are inserted again. `schema_version`, `user_version`, and `changes()` stay put. Inside an open transaction the pages stay, `SQLS.chg` is 2, `COMMIT` rebuilds, and `ROLLBACK` keeps the old image. A `WITHOUT ROWID` table, a root page of 1 or less, an in-memory database, and a dead page image return success and do not refill. Bare `REINDEX` is still `syntax`. An autoindex name rebuilds here.
- [ ] `EXPLAIN QUERY PLAN` prints `SEARCH` only when the executor seeks. Do not print `AUTOMATIC COVERING INDEX`. Do not lock a `BLOOM FILTER` row or a scalar-subquery plan row.

These `ORDER BY` cases keep the sort until their own slice: an output alias that hides the column, `NULLS`, `COLLATE`, `DISTINCT`, `GROUP BY`, `HAVING`, windows, aggregates, compounds, and a WITHOUT ROWID secondary index. A non-prefix term, `LAST 2 TERMS`, and an extra column on a one-column index still sort.

### Layer 11 — correctness

The old round list (in-place commits, built-ins, TEMP, index lookup) is not this layer.

- [x] `total()` printer (`G1.TotTxt`). The numeric value stays the real `-2^64`.
- [x] `length()` of non-ASCII text is a code point, so `A`, U+00E9, and U+1F600 are 1 (2026-12-05, `GAP1_OK`, both allocators, not committed). Without ICU, `upper` / `lower` leave non-ASCII bytes unchanged. `substr` and `instr` count code points. `LIKE` `_` and `GLOB` `?` match one code point. An `ESCAPE` is one code point, and an empty or two-character escape is `ESCAPE expression must be a single character`. The decode table is `Library.SQLUtf8.ailang`. The grep tables were not edited. ASCII `LIKE` plans stay the `G1.IxLike` locks.
- [x] `sqlite_schema.name` keeps the CREATE spelling. Rows follow creation order (`SQLS.ord`), not the file rowid (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). `WHERE name=` is binary, so `name='foo'` misses `Foo`. Table lookup stays case-insensitive (`insert into foo` finds `Foo`). `ALTER TABLE Foo RENAME TO FOOZ` keeps the slot and the new spelling. `DROP` then `CREATE` appends. An integer primary key adds one `sqlite_autoindex` row. `analyze schA` appends `sqlite_stat1`. The slice is in-memory. Lexer scratch used by the spelling walk is pushed and popped, so a later statement is not `near "…"`.
- [x] `recursive_triggers` stays off until set (2026-12-05). Off, a nested fire is skipped, so an insert trigger that inserts `new.a+1` leaves two rows. On, a `WHEN` chain runs until the `WHEN` stops it. There is no engine depth cap. `changes()` after a committed chain stays 1.
- [x] SQLite compile-time caps are not SQL and are not enforced (2026-12-05). No column cap of 2000, no compound-SELECT cap of 500, no function-argument cap of 127, no expression-depth cap of 1000, no 10-database attach cap, no trigger-depth cap of 1000, and no `?1`..`?250000` parameter cap. `?0` takes the next number. `?250001` is a real placeholder. `string or blob too big` still fires on the paths that already had it.

### Layer 12 — second database file

- [x] ATTACH of `:memory:`, `''`, and NULL is an empty in-memory schema. There is no 10-database cap.
- [x] ATTACH of a real path opens that file. DETACH closes its descriptor (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). `select` reads the file's rows. A missing path creates an empty database. A directory is `unable to open database: <path>`. A non-database file is `file is not a database`. The path text stored for `database_list` stays the text as written. Main `schema_version`, `user_version`, and `changes()` stay put across the attach itself. `INSERT`, `UPDATE`, and `DELETE` write that file back (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). Python sqlite3 3.46.1 sees the rows, the index, `user_version` 7, and `schema_version` 2. `changes()` after the delete is 1. A transaction that writes two files uses a master journal.
- [x] `VACUUM INTO` writes a new file (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). Python sqlite3 3.46.1 opens it and sees the rows and indexes. The source connection, its file, `schema_version`, `user_version`, and `changes()` stay put. An in-memory database can write a path. An existing path is `output file already exists` and is not modified. An attached schema is still `cannot vacuum into a file`. `cannot VACUUM from within a transaction`, `non-text filename`, and `attempt to write a readonly database` are unchanged. Temp `VACUUM` is still a no-op.
- [x] A transaction that spans databases uses a master journal (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, `/tmp/sql_gap1_mj.x` 2396020 and `AILANG_LINSCAN=0` `/tmp/sql_gap1_mj0.x` 2449268, not committed). Two or more file databases, when synchronous is not OFF and the connection is not WAL, keep each rollback journal, write a super-journal named `path-mj` plus 8 hex digits, and append the sqlite 3.46 trailer: sentinel page `PENDING_BYTE/pageSize+1`, the name, its length, the signed-byte checksum, and the journal magic. FULL and EXTRA place that trailer on the next 512-byte sector. The master body is each journal pathname followed by a NUL. Deleting the super-journal is the commit point. Python sqlite3 3.46.1 rolls both files back to the old rows while that file still exists, and keeps the new rows when the trailer names a file that is already gone. The master stays until the last child journal is played. A single-file commit still deletes `path-journal` and writes no trailer. A memory main names the master from the first dirty attached path.
- [x] Indexes, views, triggers, CREATE TABLE AS SELECT, and 3-part names on an attached schema (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). Stored SQL is unqualified, so a reload does not name `aux`. Python sqlite3 3.46.1 sees `user_version` 7, `schema_version` 6, objects `t` / `ti` / `ti2` / `v` / `tr` / `u`, rows `(1,'q'),(3,'z'),(8,'z'),(9,'z')`, `u` row `(3,)`, and `integrity_check` ok. The trigger fires again after reattach. `aux.t.a` and `main.mainrow.a` resolve. A view `ORDER BY` sorts. Main `schema_version` stays 11 and `user_version` stays 3. CTAS is stored as `CREATE TABLE u(a int)`. `aux.t.*` is not implemented. `MarkFrame` keeps the schema tag in `qexpr`, not `qhold`.

### Layer 13 — SQL completeness

- [x] `REGEXP` / `MATCH` lower to calls and fail. A matcher forks `Library.Regex_Thompson` under a new name and does not edit the grep library.
- [x] `ROWS` / `RANGE`, `row_number`, `rank`, `dense_rank`.
- [x] Named `WINDOW`, `GROUPS`, `EXCLUDE`, `lag`, `lead`, `first_value`, `last_value`, `nth_value`, `percent_rank`, `cume_dist`, `ntile` (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). The 80-byte spec was not grown (`+56` exclude, `+72` base name). A call uses the last definition of a name. Locked `rank` / `dense_rank` / `row_number` rows stayed. Still out: a window call inside a frame bound, keyword window names, quoted names, and sqlite's frame coercion for inverted `ROWS` / `RANGE`.
- [x] Writable CTEs in the sqlite sense: `WITH` before `INSERT`, `UPDATE`, and `DELETE` (2026-12-05, `GAP1_OK`, both allocators, full `sql_gap1`, not committed). `with x(a) as (select 9) insert into t select a from x` writes the CTE row. A write inside the CTE body is `near "update": syntax error`. Recursive `SELECT` CTEs stay.
- [ ] `incremental_vacuum`. `auto_vacuum=incremental` sets the header bit. Deletes still compact.
- [x] `DROP` of `sqlite_master` is `table sqlite_master may not be dropped`. `ALTER` of an existing `sqlite_stat1` is `table sqlite_stat1 may not be altered` (2026-12-05, `GAP1_OK`, both allocators, not committed). `sqlite_schema` uses the master text. `sqlite_temp_schema` uses `sqlite_temp_master`. `IF EXISTS` does not bypass the drop. `sqlite_stat1` may be altered only before `ANALYZE` creates it.
- [ ] Statement boundaries. `Exec` of `select 1 select 2` is `near "select": syntax error` (2026-12-05, same slice). `select 1; select 2` still returns the second result. Prepare of that text still fails with the exact word `syntax` (`G1.PNone`). Prepare-time `no such table: t` fails at run today with the short `no such table`.
- [x] JSON value model (`G1.JsonVal`). See the lock below.
- [x] `json_pretty` matches 3.46.1 (2026-12-05, `GAP1_OK`, both allocators, not committed). The default indent is four spaces. `json()` stays minified.
- [x] `json_valid` rejects a trailing comma and `5.` unless flag bit 2 (JSON5) is set (2026-12-05, same slice). Flags outside 1..15 fail. `JParse.cmt` still defaults to 0. A `json_valid` call restores the flag, so a later `json('5.')` is still `5.0`. Do not change `SHash` or `Library.SQLTvf.ailang`.
- [ ] JSON fuzzer gate (the Results row). Seed 1 / 40 expressions / bad 0 is not that gate.
- [ ] `sqlite_offset`, once a cursor exists.
- [x] Pragmas in: `table_info`, `table_xinfo`, `index_list`, `index_info`, `foreign_key_list`, `foreign_key_check`, `table_list`, `function_list`, `database_list`, `user_version`, `application_id`, `schema_version`, `journal_mode`, `synchronous`, `busy_timeout`, `foreign_keys`, `defer_foreign_keys`, `integrity_check`, `quick_check`, `page_size`, `page_count`, `freelist_count`, `wal_checkpoint`, `cache_size`, `encoding`, `auto_vacuum`, `recursive_triggers`, `optimize`, `compile_options`, `case_sensitive_like`, `query_only`. An unknown name returns no rows. `optimize` returns success and does not run ANALYZE.
- [x] The pragma names above read and store (2026-12-05, `GAP1_OK`, both allocators, not committed). `index_xinfo` and `collation_list` read the real catalog. `module_list` returns no rows, because no virtual-table module is built in. `data_version` is the constant 1. `locking_mode`, `journal_size_limit`, `wal_autocheckpoint`, `max_page_count`, `secure_delete`, `temp_store`, `read_uncommitted`, `ignore_check_constraints`, `writable_schema`, `trusted_schema`, `reverse_unordered_selects`, `automatic_index`, `cell_size_check`, `analysis_limit`, `hard_heap_limit`, `soft_heap_limit`, and file `mmap_size` store the value and do not change the pager, the planner, or the allocator. `CHECK` still runs. `sqlite_` names stay reserved. `EXPLAIN` does not print `AUTOMATIC`. On a memory database `mmap_size` returns no row. `lock_status`, `stats`, and `shrink_memory` return no row. `user_version` stays the header value. `busy_timeout` stays 5000. `compile_options` stays `THREADSAFE=0`. Debug traces (`parser_trace`, `vdbe_trace`, `vdbe_listing`) stay out until asked.

### Layer 14 — virtual tables

- [x] User `CREATE VIRTUAL TABLE` is `no such module: NAME`. A loaded virtual table is a rootpage-0 shell. SELECT, INSERT, UPDATE, and DELETE of that name fail `no such module: NAME`.
- [ ] Module API: `xCreate`, `xConnect`, `xBestIndex`, `xFilter`, `xNext`, `xColumn`, `xEof`, `xRowid`, `xUpdate`, plus transaction, rename, savepoint, and destroy.
- [ ] One module at a time: `json_each` and `json_tree` as modules (the table-valued path already works), `dbstat`, `sqlite_dbpage`, `fts5`, `rtree` and `rtree_i32`, then `fts3`, `fts4`, and the aux tokenizers only when that slice claims them.
- [ ] Hidden-column `WHERE` form of `generate_series`. This host has no series module, so the TVF follows series.c 3.46.1.

### Layer 15 — pager

- [ ] Incremental page writes for the cases that still rebuild: WAL on, autovacuum (header offset 52 nonzero), reserved bytes, WITHOUT ROWID.
- [ ] A commit fsyncs the dirty pages. Today a commit fsyncs the whole file.
- [ ] The page cache serves a lookup without decoding the whole table.
- [ ] A file that grows past the pending-byte page stays aligned, and `integrity_check` passes.
- [x] Crash safety stays the rollback journal. Acceptance stays `kill -9` and `integrity_check`.

### Still open inside finished layers

- [ ] Authorizer actions not wired: create index 1, create temp index 3, create temp trigger 5, create temp view 6, create trigger 7, create view 8, drop index 10, drop table 11, drop temp index 12, drop temp table 13, drop temp trigger 14, drop temp view 15, drop trigger 16, drop view 17, attach 24, detach 25, alter table 26, reindex 27, analyze 28, create vtable 29, drop vtable 30, savepoint 32, recursive 33.
- [ ] Hooks: preupdate, wal, trace, profile, progress handler. No user busy callback. The built-in schedule stays. The default timeout stays 5000 ms.
- [ ] Application-defined functions and collations. `BINARY`, `NOCASE`, and `RTRIM` exist.
- [ ] Online backup and incremental blob I/O.
- [x] `last_insert_rowid`, `changes`, `total_changes`, `SQL.Prepare`.

## Out of scope unless asked

`THREADSAFE=1`, `load_extension` of a C shared library, ICU, the session extension, `sqlite3_deserialize`, SEE encryption, and matching every TCL test.

## Locks — do not reopen

EQP describes this executor. These plans stay as they are: no-WHERE `select b from rng order by a` is `SCAN rng USING INDEX rng_a`; the locked LEFT JOIN row is `I1|I0|I0|TSCAN ext,I2|I0|I0|TSCAN exu`; `order by b` that still sorts keeps `SEARCH` plus the b-tree. `UPDATE` / `DELETE` `SEARCH` phrases in `G1.IxEq`, `G1.IxRg`, and `G1.IxWalk` stay, and those seeks are not `COVERING`. `update nul set c = 'x' where d is null` stays `TSCAN nul`. `UPDATE FROM`, `LIMIT` / `ORDER BY`, a trigger on the target, and `WITHOUT ROWID` stay `SCAN`. `G1.IxIn` stays: value-list `IN` and a same-column `OR` are one `SEARCH`; `+a`, mixed `OR`, `NOT IN`, `IN ()`, `IN (select …)`, `IN tablename`, and `a > (select 1)` stay `TSCAN`. Do not edit `G1.TotTxt`, `G1.IxNull`, `G1.IxIn`, or the existing checks inside `G1.JsonVal`. Append new checks.

JSON, already locked by `G1.JsonVal`:

- The tag stays 16 bytes. A negative type selects a box. `VTag` reports `SQLV.JSON` as text. `typeof(json(...))` is text.
- `json()` minifies source tokens. Number text, escape text, key order, and duplicate keys stay. Extract decodes. Duplicate-key lookup and edit are the first match.
- Digit-only tokens are type integer, including values that do not fit int64. `.` / `e` / `E` is real. A fitting integer extracts as integer. Overflow stays type integer and extracts as real. Do not special-case min int64 in the parser.
- `JSON.CanonReal` rewrites only a bare leading or trailing dot and one leading plus. `1e3`, `1.0`, `1.10`, `5.00`, `0e0`, and `-0.0` stay exact. `json('01')` stays malformed. Infinity is `9e999`. NaN is `null`.
- `$a`, `$.`, `''`, path integer `1`, and `nope` stay hard errors. `$[x]` on a non-array is a no-op. The same path on an array is `bad JSON path`. `json_set` / `json_insert` of a missing key whose next leg is a malformed index is an error. A valid `[0]` on a missing key stays the current no-op. Do not build the intermediate array in a drive-by.
- Comments are skipped only while `SQLJS.j5` or `JParse.cmt` is set. `JParse.cmt` defaults to 0 so DAW and AIMacro stay unchanged. `json_valid` sets the flag only for bit 2. `json_error_position` sets it. Do not change `SHash`. Objects built with `Set*` and no order list keep the `SHash.Keys` path.
- `json_each` / `json_tree` live in `Library.SQLTvf.ailang`. Do not edit that parser or their type tags in a JSON slice.

Register rules for new code: new functions take at most 3 arguments unless a 4th is required. Copy inputs to locals or pool slots before a call, and re-read them after. Do not nest `RDMEM` inside a `CALL`. Adding a field goes at the end of a fixed pool. `SQLJS.mode` is connection image at SQLConn offset 2584. Do not use it as scratch.

Build from the repo root with `./ailang.x`. The second positional is the output path. `AILANG_LINSCAN=0` is the character `0`. Do not set `AILANG_LIB_PATH` from the repo root. A program that should run ends with `RunTask(Main)`. `GAP1_OK` comes from running the binary, not from the compile.
