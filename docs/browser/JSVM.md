# Ailang JSVM

The JavaScript virtual machine in the browser stack. This file replaces `docs/browser/JS_ENGINE_MASTER.md`.

**Written:** 2026-11-27. **Repo:** `/home/bob/Ailang-Self-Hosting-`.

Older plans in this directory (`js-engine-design.md`, `claude-js.md`, `JS-MasterPlan.md`, `JS-DEPENDENCY-PLAN.md`, `JS-USABILITY-PLAN.md`, `JS_BUILTINS_PLAN.md`) keep historical notes. Their line counts and August 2026 scores are not the map. The browser shell paths are in [`BROWSER.md`](./BROWSER.md).

## Pipeline

```
JSEngine_LoadPage / JSEngine_EvalString
  JSLexer → JSParser → JSCompiler → JSVM_Load / JSVM_Run
                              ↕
                         JSRuntime values
                              ↕
                    JSBridge native ids ↔ HTML DOM
```

Page entry is `Librarys/Browser/Library.JSEngine.ailang`. The shell that loads a URL is `Applications/browser_ipc.ailang`, which imports `JSEngine`.

Public engine calls: `JSEngine_Init`, `JSEngine_LoadPage`, `JSEngine_Run`, `JSEngine_EvalString`, `JSEngine_Tick`, `JSEngine_FireDOMEvent`.

VM calls on `Librarys/Browser/Library.JSVM.ailang`: `JSVM_Init`, `JSVM_Load`, `JSVM_Run`, `JSVM_SetMaxSteps`.

## Where to edit

Open the orchestrator. Bodies live in the part files it imports. Several names that used to be the whole subsystem are now shells.

| You want | Open this | Lines | Bodies moved to |
|---|---|---:|---|
| Page scripts, timers, DOM events | `Librarys/Browser/Library.JSEngine.ailang` | 1280 | this file |
| Stack, frames, globals | `Librarys/Browser/Library.JSVM.ailang` | 3515 | also `JSVM/Library.JSVMOpPart1.ailang` … `OpPart13` |
| One opcode step | `Librarys/Browser/JSVM/Library.JSVMDispatch.ailang` | 1383 | `JSVM_Step` only; opcode bodies are the OpParts |
| Realm install | `Librarys/Browser/JSVM/Library.JSVMBuiltins.ailang` | 13 | `JSVMBuiltinsPart1` (install), `Part2` (async/generator next), `Part3` (eval / `JSVM__CallFunc`) |
| Array methods | `Librarys/Browser/JSVM/Library.JSVMArrayMethods.ailang` | 4677 | still this file; mutators and `toReversed`/`toSorted`/`toSpliced`/`with` are sibling files |
| String methods | `Librarys/Browser/JSVM/Library.JSVMStringMethods.ailang` | 19 | `JSVMStrPart2` dispatch, `Part3` name match, `Part4` RegExp methods |
| TypedArray, ArrayBuffer, DataView | `Librarys/Browser/JSVM/Library.JSVMTypedArray.ailang` | 3601 | this file |
| Promise jobs | `Librarys/Browser/JSVM/Library.JSVMPromiseJobs.ailang` | 228 | reactions; combinators are `Library.JSBridgePromise.ailang` |
| `eval` / `new Function` | `Librarys/Browser/JSVM/Library.JSVMEval.ailang` | 2641 | this file |
| Lexer | `Librarys/Browser/Library.JSLexer.ailang` | 3182 | this file |
| Parser | `Librarys/Browser/Library.JSParser.ailang` | 1014 | `JSParser/Library.JSParseExpr.ailang`, `Library.JSParseStmt.ailang` |
| Compiler | `Librarys/Browser/Library.JSCompiler.ailang` | 2274 | `JSCompiler/Library.JSCompExpr.ailang` and `Library.JSCompStmt.ailang` (that one is 24 lines and imports Stmt parts 1–7 plus Node parts) |
| Values, coerce, objects | `Librarys/Browser/Library.JSRuntime.ailang` | 1162 | `JSRuntime/Library.JSRTCoerce.ailang`, `JSRTObject`, `JSRTBigInt`, `JSRTGc`, `PropTable` |
| DOM / host natives | `Librarys/Browser/Library.JSBridge.ailang` | 655 | `Library.JSBridgePart1.ailang` … `Part16`, plus Map, Set, WeakMap, WeakSet, Promise, Reflect |
| RegExp | `Librarys/Browser/Library.JSRegex.ailang` | 4015 | property tables in `Library.JSRegexPropData.ailang` (generated) |

Other VM parts, imported by `Library.JSVM.ailang`: `JSVMErrors`, `JSVMArgs`, `JSVMSymbolOps`, `JSVMFnProto`, `JSVMObjectMethods`.

Numbers: `Library.JSNumParse.ailang`, `Library.JSNumDtoa.ailang`, `Library.JSNumFormat.ailang`, `Library.JSMathExtra.ailang`, `Library.JSMathNarrow.ailang`.

`Library.JSJIT.ailang` is imported by the VM. `Library.JSValidate.ailang` is imported by the engine. `Library.JSOop.ailang` is not on that import graph. `Library.JSOptStubs.ailang` exists so the harness can avoid importing the compiler's linear scan.

Host surface registered from `JSEngine__RegisterBridgeGlobals`: `document`, `console`, `Math`, `window`, `location`, `navigator`, `setTimeout`, `setInterval`, `clearTimeout`, `parseInt`, `requestAnimationFrame`, `cancelAnimationFrame`, `fetch`. Element wrappers include `innerHTML`, attributes, tree mutation, and layout metric getters. `sessionStorage` is the same object as `localStorage`. Handler ids for fetch, rAF, and storage are declared on `Library.JSBridge.ailang`; the handler bodies are in the Part files (fetch and storage in Part13). This list is registration, not a Web-platform conformance claim.

## test262

Latest recorded full suite on disk. Not re-run for this document. JSON files have `total_tests`, `wall_time_s`, and per-test `status`. There is no skip count.

| Run | Pass | Fail | Timeout | Total | pass/total |
|---|---:|---:|---:|---:|---:|
| `results/test262_full_2026-11-15_reg70s.json` | 38017 | 11481 | 225 | 49723 | 76.5% |
| `results/test262_full_2026-11-15_reg70q.json` | 37975 | 11528 | 220 | 49723 | 76.4% |
| `results/test262_full_2026-11-15.json` | 37805 | 11692 | 226 | 49723 | 76.0% |
| `results/test262_full_2026-11-12.json` | 37004 | 12507 | 212 | 49723 | 74.4% |
| `results/test262_full_2026-11-11.json` | 35601 | 13916 | 206 | 49723 | 71.6% |
| `results/test262_full_2026-11-09.json` | 35392 | 14133 | 198 | 49723 | 71.2% |

`reg70s` is the newest file (2026-11-15 22:20). It is a batch run. The runner's printed Pass% drops timeouts from the denominator: 38017 / (38017+11481) = 76.8%. No sibling note names the `reg70s` binary. `reg70q` is the earlier batch the same day.

JS sources under `Librarys/Browser` are timestamped 2026-11-17, and these four files are timestamped 2026-11-19:

- `Librarys/Browser/JSCompiler/Library.JSCompNodePart1.ailang`
- `Librarys/Browser/JSCompiler/Library.JSCompStmtPart6.ailang`
- `Librarys/Browser/JSCompiler/Library.JSCompStmtPart7.ailang`
- `Librarys/Browser/JSRuntime/Library.JSRTObject.ailang`

Treat 38017/49723 as the last recorded score. It is not a score of the tree on 2026-11-27.

### `reg70s` by area

| Area | Pass | Total | pass/total |
|---|---:|---:|---:|
| language | 22736 | 23635 | 96.2% |
| built-ins | 14049 | 23518 | 59.7% |
| annexB | 598 | 1086 | 55.1% |
| staging | 634 | 1484 | 42.7% |

Built-ins with the most tests in that same file:

| Built-in | Pass / total | pass/total |
|---|---:|---:|
| Temporal | 0 / 4588 | 0% |
| Object | 3186 / 3414 | 93.3% |
| Array | 2808 / 3083 | 91.1% |
| RegExp | 784 / 1945 | 40.3% |
| TypedArray | 1163 / 1438 | 80.9% |
| String | 1025 / 1334 | 76.8% |
| Promise | 635 / 677 | 93.8% |
| Date | 110 / 618 | 17.8% |
| DataView | 477 / 561 | 85.0% |
| Function | 466 / 515 | 90.5% |
| Iterator | 26 / 510 | 5.1% |
| Atomics | 11 / 382 | 2.9% |
| ArrayBuffer | 81 / 196 | 41.3% |
| Proxy | 98 / 311 | 31.5% |
| SharedArrayBuffer | 0 / 104 | 0% |
| Set | 382 / 383 | 99.7% |
| Map | 197 / 204 | 96.6% |
| Reflect | 153 / 154 | 99.4% |
| Symbol | 98 / 98 | 100% |

90% of 49723 is 44751 passes. `reg70s` is 6734 short of that. Temporal alone is 4588 failures.

## Run

From the repo root, after the compiler binary exists:

```bash
./ailang.x JS-tests/test262_harness.ailang test262_harness.x
./ailang.x JS-tests/test262_harness_batch.ailang test262_harness_batch.x
python3 tools/test262_runner.py --full -j 8 --timeout 12 \
  --output-json results/test262_full_TIP.json
```

Do not overwrite `results/test262_full_2026-11-15_reg70s.json` or the other dated November JSON files.

## Still large

Preference is about 2000 lines per library file. These are over that:

| Lines | File |
|---:|---|
| 13814 | `Library.JSRegexPropData.ailang` (generated data) |
| 4677 | `JSVM/Library.JSVMArrayMethods.ailang` |
| 4015 | `Library.JSRegex.ailang` |
| 3977 | `JSParser/Library.JSParseStmt.ailang` |
| 3844 | `JSRuntime/Library.JSRTCoerce.ailang` |
| 3601 | `JSVM/Library.JSVMTypedArray.ailang` |
| 3515 | `Library.JSVM.ailang` |
| 3182 | `Library.JSLexer.ailang` |
| 3121 | `JSParser/Library.JSParseExpr.ailang` |
| 2733 | `JSRuntime/Library.JSRTObject.ailang` |
| 2641 | `JSVM/Library.JSVMEval.ailang` |
| 2274 | `Library.JSCompiler.ailang` |
| 2147 | `Library.JSBridgePromise.ailang` |

## Not done

Language is the strong area on the last recorded run. The full suite is not. Empty or thin on that run: Temporal, SharedArrayBuffer, Atomics, Iterator, Date, Proxy traps, RegExp (including unicode property escapes; the BMP tables exist and the pass rate is still 40%). Resizable ArrayBuffer and BigInt TypedArray were the old desert leftovers; this file does not claim they are finished.

A general website is a browser-shell problem as well as a VM problem. See [`BROWSER.md`](./BROWSER.md).
