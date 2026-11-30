# Library.HTTP (ailang)

## NAME
`Library.HTTP` — HTTP/1.1 client via curl subprocess with streaming line-read

## SYNOPSIS
```ailang
LibraryImport.HTTP
```
> Requires: `LibraryImport.Arena`, `LibraryImport.StringUtils`

## DESCRIPTION

HTTP is a **curl-backed** HTTP/1.1 client. It forks a `curl` subprocess for
each request, piping stdin/stdout. Curl handles TLS 1.3, IPv6, redirects,
chunked encoding, and keepalive — the library provides a thin streaming
wrapper and line-oriented read API.

Two modes are provided:

| Mode | Functions | Use when |
|------|-----------|----------|
| **One-shot** | `Get`, `Post` | Simple request/response, body fits in memory |
| **Streaming** | `GetStream`, `PostStream`, `ReadLine`, `ReadLineTimeout`, `CloseStream` | SSE, chunked responses, large downloads |

The library uses raw Linux syscalls (`fork`, `execve`, `pipe`, `read`, `poll`,
`wait4`) — no libc dependency beyond the `curl` binary on `PATH` (default
`/usr/bin/curl`, overridable via `HConst.CURL_PATH`).

---

## ONE-SHOT API

### GET

```
HTTP.Get(url, headers_str)  → Address (body String) or 0
```

Sends a GET request, drains the response body into a single heap-allocated
string, and returns it regardless of HTTP status code. Returns **0** only on
spawn/pipe/config failure.

### POST

```
HTTP.Post(url, headers_str, body_str)  → Address (body String) or 0
```

Sends a POST request with `body_str` as the request body (Content-Type must
be set via `headers_str`). Otherwise identical to `Get`.

---

## STREAMING API

### Starting a stream

```
HTTP.GetStream(url, headers_str, conn_to, max_to)  → Address (handle) or 0
HTTP.PostStream(url, headers_str, body_str, conn_to, max_to)  → Address (handle) or 0
```

Spawns `curl` and returns a **stream handle** (96-byte heap allocation). The
handle is opaque; pass it to `ReadLine`/`ReadLineTimeout`/`GetStatus`/`CloseStream`.

Parameters:
- `url` — null-terminated URL string
- `headers_str` — newline-separated header lines, or 0 for none
- `body_str` — request body (PostStream only), or 0
- `conn_to` — connect timeout in milliseconds (converted to whole seconds for `--connect-timeout`, default 10s when `<= 0`)
- `max_to` — total request timeout in milliseconds (converted to whole seconds for `-m`, default 180s when `<= 0`)

To keep sensitive URLs and `Authorization` headers out of `/proc/<pid>/cmdline`, headers and the URL are piped to curl via `-K /dev/fd/3` (and scrubbed in parent memory), while curl reports HTTP status metadata on `/dev/fd/4` (`-w "%output{/dev/fd/4}..."`).

### Status & Metadata Inspection (Streaming Handles)

```
HTTP.GetStatus(handle)      → Integer (HTTP status code, e.g. 200, or 0)
HTTP.GetRetryAfter(handle)  → Integer (Retry-After seconds, or 0)
HTTP.GetExitCode(handle)    → Integer (curl process exit code)
HTTP.GetRequestId(handle)   → Address (request-id string, or 0)
HTTP.GetErrorMsg(handle)    → Address (curl error message string, or 0)
```

### Reading lines

```
HTTP.ReadLine(handle, out_buf, maxlen)  → Integer
HTTP.ReadLineTimeout(handle, out_buf, maxlen, timeout_ms)  → Integer
```

Reads the next line from the curl stdout pipe. Lines are delimited by `\n`;
trailing `\r` is stripped. The decoded line is copied into the caller-provided
`out_buf` (up to `maxlen` bytes). Longer lines are silently truncated.

Return values:

| Return | Meaning |
|--------|---------|
| ≥ 0   | Line length copied into `out_buf` (0 = blank line, just `\n`) |
| -1    | EOF — stream exhausted or closed |
| -2    | Timeout — no data available after `timeout_ms` milliseconds (**ReadLineTimeout only**) |

`ReadLine` blocks until a line is available or EOF.

`ReadLineTimeout` polls with `SYS_POLL` before blocking. When no data is ready
within `timeout_ms`, it returns `-2` — the caller should tick animations/UI
and retry. The handle remains valid and subsequent calls will continue reading.

### Closing a stream

```
HTTP.CloseStream(handle)  → void
```

Closes the stdout pipe, waits for the curl child process (non-blocking
`wait4`), frees the internal line buffer and handle. Safe to call on 0.

---

## HEADERS FORMAT

`headers_str` is a **newline-separated** string of HTTP header lines:

```
"Authorization: Bearer sk-abc123\nContent-Type: application/json\n"
```

Each non-empty line becomes a separate `-H "<line>"` argument to curl. Empty
lines are ignored. No trailing newline is required. Pass **0** if no headers
are needed.

---

## INTERNALS

### Stream handle layout (40 bytes)

| Offset | Size | Field |
|--------|------|-------|
| 0  | 4 | `stdin_fd` (always -1 after spawn; parent closes it) |
| 4  | 4 | `stdout_fd` (read end of stdout pipe) |
| 8  | 8 | `pid` (curl child PID) |
| 16 | 8 | `line_buf` (Address of 8192-byte ring buffer) |
| 24 | 4 | `buf_pos` (read cursor) |
| 28 | 4 | `buf_end` (end of valid data) |
| 32 | 4 | `eof_flag` (1 once read returns 0/error) |
| 36 | 4 | reserved |

### Constants (`HConst`)

| Constant | Default | Meaning |
|----------|---------|---------|
| `CURL_PATH` | `/usr/bin/curl` | Path to curl binary (set before first request) |
| `MAX_HEADERS` | 32 | Maximum header lines (internal limit) |
| `READ_BUF_SZ` | 8192 | Internal line buffer size |

### Syscall constants (`HSys`)

The library uses raw syscall numbers: `SYS_READ`(0), `SYS_WRITE`(1),
`SYS_OPEN`(2), `SYS_CLOSE`(3), `SYS_POLL`(7), `SYS_PIPE`(22),
`SYS_DUP2`(33), `SYS_FORK`(57), `SYS_EXECVE`(59), `SYS_EXIT`(60),
`SYS_WAIT4`(61), `SYS_FCNTL`(72).

---

## MEMORY

| Allocation | Freed by |
|---|---|
| Stream handle (40 bytes) | `CloseStream` |
| Internal line buffer (8192 bytes) | `CloseStream` |
| One-shot body string | **Caller** (`Deallocate`) |
| Duplicated header lines (internal) | **Caller** (strings aliased into argv, freed after child exits) |

---

## EXAMPLE: One-shot GET

```ailang
LibraryImport.HTTP

SubRoutine.Main {
    Arena_Init()
    body = HTTP.Get("http://example.com/api/status", 0)
    IfCondition EqualTo(body, 0) ThenBlock: {
        PrintMessage("[ERROR] HTTP.Get failed\n")
        Exit(1)
    }
    PrintMessage(body)
}

RunTask(Main)
```

## EXAMPLE: One-shot POST with JSON

```ailang
LibraryImport.HTTP
LibraryImport.JSON

SubRoutine.Main {
    Arena_Init()

    // Build JSON body
    payload = JSON.NewObject()
    JSON.SetString(payload, "prompt", "Hello")
    JSON.SetNumber(payload, "max_tokens", 256)
    body_json = JSON.Serialize(payload)

    // Headers
    hdr = "Content-Type: application/json\nAuthorization: Bearer sk-...\n"

    resp = HTTP.Post("https://api.example.com/v1/chat", hdr, body_json)
    IfCondition NotEqual(resp, 0) ThenBlock: {
        PrintMessage(resp)
    }
    JSON.Free(payload)
}

RunTask(Main)
```

## EXAMPLE: Streaming SSE

```ailang
LibraryImport.HTTP

SubRoutine.Main {
    Arena_Init()

    hdr = "Authorization: Bearer sk-...\nContent-Type: application/json\n"
    body_json = "{\"stream\":true}"
    handle = HTTP.PostStream("https://api.example.com/v1/stream", hdr, body_json, 10000, 900000)
    IfCondition EqualTo(handle, 0) ThenBlock: {
        PrintMessage("[ERROR] PostStream failed\n")
        Exit(1)
    }

    line_buf = Allocate(1048576)  // 1 MB line buffer
    WhileLoop 1 {
        line_len = HTTP.ReadLineTimeout(handle, line_buf, 1048575, 15)
        IfCondition LessThan(line_len, 0) ThenBlock: {
            IfCondition EqualTo(line_len, -1) ThenBlock: { BreakLoop }     // EOF
            IfCondition EqualTo(line_len, -2) ThenBlock: { ContinueLoop }  // timeout, retry
        }
        IfCondition GreaterThan(line_len, 0) ThenBlock: {
            WRMEM_8(line_buf, line_len, 0)  // null-terminate
            // Process line_buf (e.g. "data: {...}")
            PrintMessage(line_buf)
            PrintMessage("\n")
        }
    }
    status = HTTP.GetStatus(handle)
    HTTP.CloseStream(handle)
    Deallocate(line_buf, 1048576)
}

RunTask(Main)
```

---

## SEE ALSO
- `Library.Socket` — raw TCP sockets (curl provides TLS, but Socket is available for direct connections)
- `Library.JSON` — serialises/parses the bodies this library transports
- `Library.StringUtils` — string operations for header/body manipulation
- `Library.HTTPServer` — server-side HTTP (separate library)

---

## VERSION
2026-05-16 — rewritten to match actual curl-backed streaming implementation

## COPYRIGHT
Copyright (c) 2025–2026 Sean Collins, 2 Paws Machine and Engineering.
Licensed under the Sean Collins Software License (SCSL).
