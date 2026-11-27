# Ailang browser

Paths for the native browser and the libraries around it. Repo root: `/home/bob/Ailang-Self-Hosting-`.

The JS virtual machine is [`JSVM.md`](./JSVM.md). This file is the shell: HTML, CSS, layout, HTTP, and the conformance libraries that are not wired into the shell.

The old plan `Librarys/Browser/Ailang Native Browser — Full Implementat` is removed. It described a shell with no shorthand, no float, no borders, and no images. Those pieces now have their own files. That is not a claim that pages match a browser.

## Run the shell

```bash
./ailang.x Applications/browser_ipc.ailang browser_ipc.x
./browser_ipc.x
```

`Applications/browser_ipc.ailang` is the browser. It expects `SysDisplay.x` already running. It imports the shell stack below, plus `JSEngine`. Canvas size in that file starts at 1024×700.

## Shell path

`browser_ipc` imports these, in this order:

| Path | Lines | Role |
|---|---:|---|
| `Librarys/Browser/Library.URL.ailang` | 500 | Browser URL parser. Not the URL Standard encoder. |
| `Librarys/Browser/Library.DNS.ailang` | 622 | Resolver cache |
| `Librarys/Browser/Library.HTTPClient.ailang` | 915 | `HTTP_Get`, plain and TLS. Imports gzip. |
| `Librarys/Browser/Library.HTTPChunked.ailang` | 217 | Chunked bodies |
| `Librarys/Browser/Library.HTTPCookie.ailang` | 358 | Cookie jar |
| `Librarys/Browser/Library.HTTPGzip.ailang` | 118 | Content-Encoding gzip (RFC 1952) and deflate (RFC 1950) via `Librarys/Deflate` |
| `Librarys/Browser/Library.HTML5Dom.ailang` | bridge | `DOM_ParseHTML5`. HTML5 tree copied into the DOM pool. |
| `Librarys/Browser/Library.HTMLTokenizer.ailang` | 1805 | Old tokenizer. Not used for page loads. |
| `Librarys/Browser/Library.HTMLDom.ailang` | 1431 | DOM node pool the layout and JS bridge walk. |
| `Librarys/Browser/Library.CSSParse.ailang` | 2647 | Stylesheet parser |
| `Librarys/Browser/Library.HTMLLayout.ailang` | 751 | Layout orchestrator. Draw-command list. |
| `Librarys/Browser/Library.HTMLRender.ailang` | 455 | Paint |
| `Librarys/Browser/Library.JSEngine.ailang` | 1280 | Script pipeline. See `JSVM.md`. |

`HTTP_Get` is the request function in `Library.HTTPClient.ailang`. There is no `HTTP_Post`. The file header says GET/POST and keep-alive. `HTTP__BuildRequest` sends `Accept-Encoding: identity` and `Connection: close`, and both call sites pass `GET`.

Registered host names that are still stubs in `Library.JSBridgePart13.ailang`:

| Name | What the code does |
|---|---|
| `fetch` | `JSBridge__DFETCH` returns `ok: false`, status 0, `"Network Error"`. It does not call `HTTP_Get`. |
| `requestAnimationFrame` | `JSBridge__DWIN_REQUEST_ANIM_FRAME` returns the number 1. Comment: scheduling is not implemented. |
| `localStorage` | get returns undefined after ignoring the key. set and remove return undefined. Comments mark them as stubs. |

`JSBridgePart16` updates the DOM for `appendChild` and `innerHTML`. Those handlers do not call `Layout_Run`. Keystrokes and hover in `Applications/browser_ipc.ailang` do. Form submit in that file builds a query string and navigates with GET.

Images are decoded from layout, not from `browser_ipc` itself:

| Path | Lines | Role |
|---|---:|---|
| `Librarys/Browser/Library.ImageDecode.ailang` | 527 | PNG. IDAT uses `LibraryImport.Deflate.Deflate`. Also used by PicView and display. |
| `Librarys/Browser/Library.JPEGDecode.ailang` | 1176 | JPEG. Imported by `Library.HTMLLayoutPositioning.ailang`. |

## Layout path

`Library.HTMLLayout.ailang` imports Colors, CSS, Flex, Table, and Engine. Engine imports the rest. Display types declared on the orchestrator include block, inline, inline-block, flex, grid, and table.

| Path | Lines | Imported by | Role |
|---|---:|---|---|
| `Librarys/Browser/Library.HTMLLayoutEngine.ailang` | 651 | HTMLLayout | Walk. Includes inline-block. |
| `Librarys/Browser/Library.HTMLLayoutCSS.ailang` | 992 | HTMLLayout, Engine | Property lookup, including shorthands. |
| `Librarys/Browser/Library.HTMLLayoutUnits.ailang` | 865 | CSS, Colors, Border | Lengths. `LY__ParseBoxShorthand` for margin and padding. |
| `Librarys/Browser/Library.HTMLLayoutBorder.ailang` | 482 | CSS | `LY__ParseBorderShorthand`, border width and color. |
| `Librarys/Browser/Library.HTMLLayoutColors.ailang` | 566 | HTMLLayout, Engine | Color |
| `Librarys/Browser/Library.HTMLLayoutColorAdv.ailang` | 1605 | Colors | Extra color parsing |
| `Librarys/Browser/Library.HTMLLayoutFlex.ailang` | 928 | HTMLLayout, Engine | Flex |
| `Librarys/Browser/Library.HTMLLayoutGrid.ailang` | 728 | Engine | Grid |
| `Librarys/Browser/Library.HTMLLayoutFloat.ailang` | 411 | Traversal, Flex, Grid | `LY__LayoutFloat` |
| `Librarys/Browser/Library.HTMLLayoutTraversal.ailang` | 1116 | Engine | Tree walk |
| `Librarys/Browser/Library.HTMLLayoutPositioning.ailang` | 1677 | Engine | Positioned boxes. Imports PNG and JPEG decode. |
| `Librarys/Browser/Library.HTMLLayoutTable.ailang` | 925 | HTMLLayout, Engine | Tables |

Files still over the ~2000-line preference: `Library.CSSParse.ailang` (2647). `Library.HTMLLayoutColorAdv.ailang` is 1605.

## HTML parsers

The Display parser stays separate. The browser and the HTML5 library share one parse.

| Path | Role |
|---|---|
| `Librarys/HTML5/` | The parser. html5lib runners call it directly. |
| `Librarys/Browser/Library.HTML5Dom.ailang` | `DOM_ParseHTML5` projects that tree into the browser DOM pool. `Applications/browser_ipc.ailang` calls this. |
| `Librarys/Browser/Library.HTMLDom.ailang` | Node pool layout, JS, and CSS already use (`DOM_GetTag`, `DOM_GetAttr`, and the rest). |
| `Librarys/Browser/Library.HTMLTokenizer.ailang` | Old shell tokenizer. `DOM_ParseString` and `JS-tests/html5lib_harness.ailang` still use it. The browser does not. |
| `Librarys/Display/Content/Library.HTMLParse.ailang` | Display UI. Do not retarget it. |

`DOM_ParseHTML5` parses with scripting on. It copies elements, text, comments, and attributes into the existing DOM pool. A `template` element's content fragment is copied as that element's children, because the shell has no `.content` object. Doctype nodes are not copied. The HTML5 parser inserts `html`, `head`, and `body`, which the old tokenizer did not.

`Librarys/HTML5/Library.HTML5.ailang` is the conformance parser (`HTML5.ParseBytes`, `HTML5.FragmentBytes`). It imports Mem, Tok, Ref, Tree, Dump, InBody, Mode, and Table. Tokenizer pieces are `HTML5Tok`, `HTML5TokMark`, `HTML5TokScript`, `HTML5TokTag`. Tree pieces include `HTML5Tree`, `HTML5Adopt`, `HTML5InBody`, `HTML5Mode`, `HTML5Table`, `HTML5Select`. Encoding is `HTML5Enc` (sniff), `HTML5Dec` / `HTML5DecMb` / `HTML5DecIx` / `HTML5DecLd` (decode), `HTML5Ec` / `HTML5EcMb` (encode). Loader is `HTML5Load` (pool `HPg`, functions `Pg.*`). Serializer is `HTML5Ser`. Named characters are `HTML5Ent` plus `HTML5EntA`, `HTML5EntB`, `HTML5EntC`.

`Librarys/HTML5/`, `Librarys/Deflate/`, `Librarys/URL/`, and `Librarys/WebSocket/` are untracked on `master` as of this writing. They are in the working tree. They are not in the last pushed commit.

## Conformance runners

Runners exist. No pass/fail log for them is checked in under `results/` or `dev/conform/`. This document does not call them green. Run one before treating a library as tested.

| Runner | Library | Corpus |
|---|---|---|
| `dev/conform/html5_tok_run.ailang` | `Librarys/HTML5` tokenizer | html5lib tokenizer tests |
| `dev/conform/html5_run.ailang` | tree construction | html5lib `*.dat` |
| `dev/conform/html5_ser_run.ailang` | `Library.HTML5Ser.ailang` | serializer tests |
| `dev/conform/html5_enc_run.ailang` | `Library.HTML5Enc.ailang` | encoding sniffer |
| `dev/conform/html5_dec_run.ailang` | decoders | `dev/conform/data/html5_dec.bin` |
| `dev/conform/html5_ec_run.ailang` | encoders | `dev/conform/data/html5_ec.bin` |
| `dev/conform/html5_load_run.ailang` | `Library.HTML5Load.ailang` | loader vectors in the runner |
| `dev/conform/html5_url_run.ailang` | `Librarys/URL/Library.URLEnc.ailang` | `dev/conform/data/html5_url.bin` |
| `dev/conform/deflate_run.ailang` | `Librarys/Deflate` | `dev/conform/deflate/` (`cases.txt`, 44 cases) |
| `dev/conform/ws_run.ailang` | `Librarys/WebSocket` | `dev/conform/ws/` (`cases.txt`, 57 cases) |

`tools/html5lib_runner.py` and `JS-tests/html5lib_harness.ailang` drive `Librarys/Browser/Library.HTMLTokenizer.ailang`. They do not import `Librarys/HTML5`.

`Librarys/URL/Library.URLEnc.ailang` is percent-encode-after-encoding and `application/x-www-form-urlencoded`. The browser's URL parser stays `Librarys/Browser/Library.URL.ailang`. They are not the same library.

Deflate is inflate only (`Deflate.Inflate` in `Librarys/Deflate/Library.Deflate.ailang`). `Library.DeflateWrap.ailang` adds gzip and zlib wrappers. `Library.HTTPGzip.ailang` and PNG decode call that stack. They do not shell out to `/usr/bin/gzip`.

WebSocket files: `Library.WsFrame.ailang`, `Library.WsSha1.ailang`, `Library.WsSocket.ailang`, `Library.WsUtf8.ailang`. The runner imports `WsSocket`. The browser shell does not.

`tree-construction/scripted` and encoding scripted tests need `document.write`. They stay off the HTML5 runners until that path exists. The JS VM does not provide it to `Librarys/HTML5`.

## Nearby libraries

Not imported by `browser_ipc`:

| Path | Role |
|---|---|
| `Librarys/Markdown/` | CommonMark-oriented parser (`Library.MD.ailang` and block, inline, emit, html, raw, ref, scan, uni) |
| `Librarys/Xml/Library.XML.ailang` | Well-formed XML subset. No namespaces, DTD, or CDATA. |
| `dev/conform/` | Also holds CommonMark and YAML runners (`run_md.py`, `run_yaml.py`). Separate from the browser shell. |

## What not to assume

- A function existing (`LY__ParseBoxShorthand`, `LY__LayoutFloat`, `IMG_DecodePNG`, fetch handler id 140) means the code is present. It does not mean a page or a conformance suite passes.
- HTML5, URLEnc, Deflate, and WebSocket have runners and fixture files. They do not have a result log in the repo.
- The last recorded JS score is in `JSVM.md`. It is older than the JS sources' timestamps.
- Display's `Library.HTMLParse.ailang` stays the OS parser. Do not retarget it.
- `Applications/browser_ipc.ailang` imports `HTML5Dom`, which imports `Librarys/HTML5`. The current `ailang.x` also fails to compile `browser_ipc` without that import: `Emit_AddRegReg` calls missing `Optimize_ScanClobberReg`. The bridge itself compiles and runs.
