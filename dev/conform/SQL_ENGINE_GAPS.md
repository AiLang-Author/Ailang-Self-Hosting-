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

`RIGHT`, `FULL`, a composite-only index, WITHOUT ROWID, an integer primary
key on the right, and a join nested on the right stay `SCAN`. Join order
that moves an indexed table ahead of the written first table is still
open. Then `REINDEX`, then the rest of the open boxes, in layer order.
A later layer can start when its inputs exist.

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
- [ ] Joins that stay `SCAN`: `RIGHT`, `FULL`, a composite-only index, WITHOUT ROWID, an integer primary key on the right, a join nested on the right. Join order that uses indexes.
- [ ] `REINDEX` rebuilds the named index, table, or collation. Today it returns success and does not rebuild. A missing name is `no such index`.
- [ ] `EXPLAIN QUERY PLAN` prints `SEARCH` only when the executor seeks. Do not print `AUTOMATIC COVERING INDEX`. Do not lock a `BLOOM FILTER` row or a scalar-subquery plan row.

These `ORDER BY` cases keep the sort until their own slice: an output alias that hides the column, `NULLS`, `COLLATE`, `DISTINCT`, `GROUP BY`, `HAVING`, windows, aggregates, compounds, and a WITHOUT ROWID secondary index. A non-prefix term, `LAST 2 TERMS`, and an extra column on a one-column index still sort.

### Layer 11 — correctness

The old round list (in-place commits, built-ins, TEMP, index lookup) is not this layer.

- [x] `total()` printer (`G1.TotTxt`). The numeric value stays the real `-2^64`.
- [ ] `length()` of non-ASCII text is the UTF-8 byte length. Python reports 1 for `A`, U+00E9, and U+1F600. `upper`, `lower`, `substr`, `instr`, and `LIKE` on non-ASCII are the same pass. Fork the grep util tables under a new name. Do not edit them.
- [ ] `sqlite_schema.name` is stored lowercase. Schema row order follows this catalog rather than the file's rowid order.
- [ ] Trigger depth. Off skips a nested fire. On, recursion is not capped. Sqlite's default is 1000.
- [ ] Runtime limits (`sqlite3_limit`): length, SQL length, column, compound select, expression depth, function arguments, vdbe opcodes, attached databases (the 10-attach cap is in), variable number (`?0` and `?250001` already fail), trigger depth. Match this host's 3.46.1 defaults on the cases a test owns.

### Layer 12 — second database file

- [x] ATTACH of `:memory:`, `''`, and NULL is an empty in-memory schema. Any other text is stored and not opened. The 11th attachment is `too many attached databases - max 10`.
- [ ] ATTACH of a real path opens that file. DETACH closes the second pager.
- [ ] `VACUUM INTO` writes that file. Today any other path is `cannot vacuum into a file` and creates nothing.
- [ ] A transaction that spans databases uses a master journal.
- [ ] Indexes, views, triggers, CREATE TABLE AS SELECT, and 3-part names on an attached schema.

### Layer 13 — SQL completeness

- [x] `REGEXP` / `MATCH` lower to calls and fail. A matcher forks `Library.Regex_Thompson` under a new name and does not edit the grep library.
- [x] `ROWS` / `RANGE`, `row_number`, `rank`, `dense_rank`.
- [ ] Named `WINDOW`, `GROUPS`, `EXCLUDE`, `lag`, `lead`, `first_value`, `last_value`, `nth_value`, `percent_rank`, `cume_dist`, `ntile`.
- [ ] Writable CTEs.
- [ ] `incremental_vacuum`. `auto_vacuum=incremental` sets the header bit. Deletes still compact.
- [ ] `DROP` of `sqlite_master` is `table sqlite_master may not be dropped`. `ALTER` of an existing `sqlite_stat1` is `table sqlite_stat1 may not be altered`.
- [ ] Statement boundaries. `select 1 select 2` returns the second result. Sqlite says `near "select": syntax error` on `Exec` too. Prepare-time `no such table: t` fails at run today with the short `no such table`.
- [x] JSON value model (`G1.JsonVal`). See the lock below.
- [ ] `json_pretty` returns minified text.
- [ ] `json_valid` accepts a trailing comma and `5.` with the default flags. Sqlite rejects both unless the JSON5 flag is set. Match 3.46.1 in its own slice. Do not change it inside another JSON edit.
- [ ] JSON fuzzer gate (the Results row). Seed 1 / 40 expressions / bad 0 is not that gate.
- [ ] `sqlite_offset`, once a cursor exists.
- [x] Pragmas in: `table_info`, `table_xinfo`, `index_list`, `index_info`, `foreign_key_list`, `foreign_key_check`, `table_list`, `function_list`, `database_list`, `user_version`, `application_id`, `schema_version`, `journal_mode`, `synchronous`, `busy_timeout`, `foreign_keys`, `defer_foreign_keys`, `integrity_check`, `quick_check`, `page_size`, `page_count`, `freelist_count`, `wal_checkpoint`, `cache_size`, `encoding`, `auto_vacuum`, `recursive_triggers`, `optimize`, `compile_options`, `case_sensitive_like`, `query_only`. An unknown name returns no rows. `optimize` returns success and does not run ANALYZE.
- [ ] Pragmas still to add: `index_xinfo`, `collation_list`, `module_list`, `data_version`, `locking_mode`, `journal_size_limit`, `wal_autocheckpoint`, `max_page_count`, `lock_status`, `secure_delete`, `temp_store`, `read_uncommitted`, `ignore_check_constraints`, `writable_schema`, `trusted_schema`, `reverse_unordered_selects`, `automatic_index`, `cell_size_check`, `mmap_size`, `analysis_limit`, `hard_heap_limit`, `soft_heap_limit`, `stats`, `shrink_memory`. Debug traces (`parser_trace`, `vdbe_trace`, `vdbe_listing`) stay out until asked.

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
