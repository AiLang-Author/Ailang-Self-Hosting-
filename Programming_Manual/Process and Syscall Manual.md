# AILang Process & Syscall API Reference

## Overview

In the self-hosting AILang compiler (`./ailang.x`), OS process and kernel operations are accessed through:

1. **`SystemCall(n [, arg1 .. arg6])`** — direct Linux x86-64 `syscall` primitive for `fork`, `execve`, `wait4`, `pipe`, `kill`, `nanosleep`, `getpid`, `read`, `write`, `mmap`, etc.
2. **Built-in exit primitives** — `Exit(code)` (`sys_exit`, syscall 60), `ProcessExit(code)` (`sys_exit_group`, syscall 231), and `HaltProgram()` (`sys_exit(0)`).

> **Compiler Drift Note:** Earlier Python-prototype manuals referenced helper builtins named `ProcessFork`, `ProcessWait`, `ProcessGetPID`, `ProcessGetTID`, `ProcessKill`, `ProcessExec`, `ProcessSleep`, `PipeCreate`, `PipeRead`, `PipeWrite`, and `WriteStderr`. Those wrapper names are **not** built into `./ailang.x` or `Librarys/` — call `SystemCall(...)` directly or define thin `Function.` wrappers as shown below.

---

## `SystemCall` Primitive

```ailang
result = SystemCall(syscall_number, arg1, arg2, arg3, arg4, arg5, arg6)
```

Arguments map directly to Linux x86-64 syscall ABI registers:

| Argument | Register |
|----------|----------|
| `syscall_number` | `RAX` |
| `arg1` | `RDI` |
| `arg2` | `RSI` |
| `arg3` | `RDX` |
| `arg4` | `R10` |
| `arg5` | `R8` |
| `arg6` | `R9` |

`SystemCall` accepts 0 to 6 arguments after `syscall_number`. The kernel return value is placed in `RAX` (negative `-errno` values on Linux x86-64 indicate failure).

```ailang
// Direct read() syscall — fd=0 (stdin), buf, 4096 bytes
n = SystemCall(0, 0, buf, 4096)

// Direct write() syscall — fd=1 (stdout), buf, n bytes
SystemCall(1, 1, buf, n)

// Write to stderr (fd=2)
err_msg = "fatal error\n"
SystemCall(1, 2, err_msg, StringLength(err_msg))

// Direct exit(0) syscall
SystemCall(60, 0)
```

---

## Built-In Exit Primitives

### `ProcessExit`

```ailang
ProcessExit(status_code)
```

Terminates **all threads** in the current process (`sys_exit_group`, Linux syscall **231**; `_kern_exit_team` on Haiku). Does not return. `status_code` defaults to `0` if omitted.

### `Exit`

```ailang
Exit(status_code)
```

Terminates the calling thread/process (`sys_exit`, Linux syscall **60**). `status_code` defaults to `0` if omitted.

### `HaltProgram`

```ailang
HaltProgram()
```

Exits immediately with status code `0` (any optional argument passed to `HaltProgram(...)` is ignored by codegen).

---

## Process Control via `SystemCall`

### Fork (`SYS_fork` = 57)

Creates a child process. Returns the child's PID (`> 0`) in the parent, `0` in the child, or `< 0` (`-errno`) on error.

```ailang
pid = SystemCall(57)
IfCondition EqualTo(pid, 0) ThenBlock: {
    // Child process
    PrintMessage("child running\n")
    ProcessExit(0)
} ElseBlock: {
    IfCondition GreaterThan(pid, 0) ThenBlock: {
        // Parent process: wait4(pid, status_ptr=0, options=0, rusage=0)
        reaped = SystemCall(61, pid, 0, 0, 0)
    } ElseBlock: {
        err = "fork failed\n"
        SystemCall(1, 2, err, StringLength(err))
        ProcessExit(1)
    }
}
```

---

### Wait (`SYS_wait4` = 61)

```ailang
// wait4(pid, status_ptr, options, rusage_ptr)
exited_pid = SystemCall(61, pid, status_ptr, options, 0)
```

| `pid` value | Meaning |
|-------------|---------|
| `> 0` | Wait for this specific child PID |
| `-1` | Wait for any child process |
| `0` | Wait for any child in the same process group |
| `< -1` | Wait for any child in process group `Abs(pid)` |

| `options` value | Meaning |
|-----------------|---------|
| `0` | Block until child exits |
| `1` (`WNOHANG`) | Return `0` immediately if no child has exited |
| `2` (`WUNTRACED`) | Also return for stopped children |

If `status_ptr` is non-zero (an `Allocate(8)` buffer), Linux writes a 32-bit `wstatus` integer there (`exit_code = BitwiseAnd(RightShift(RDMEM_32(status_ptr, 0), 8), 255)`).

---

### Process & Thread IDs (`SYS_getpid` = 39, `SYS_gettid` = 186)

```ailang
pid = SystemCall(39)    // Current process ID
tid = SystemCall(186)   // Current kernel thread ID
```

---

### Signals (`SYS_kill` = 62)

```ailang
result = SystemCall(62, pid, signal)
```

Returns `0` on success, `< 0` (`-errno`) on error.

| Value | Name | Meaning |
|-------|------|---------|
| `1` | `SIGHUP` | Hangup |
| `2` | `SIGINT` | Interrupt (`Ctrl+C`) |
| `9` | `SIGKILL` | Force kill — cannot be caught or ignored |
| `15` | `SIGTERM` | Graceful termination request |
| `18` | `SIGCONT` | Continue if stopped |
| `19` | `SIGSTOP` | Stop process |

```ailang
// Graceful shutdown first, force if needed
rc = SystemCall(62, child_pid, 15)
IfCondition LessThan(rc, 0) ThenBlock: {
    SystemCall(62, child_pid, 9)
}
```

---

### Execute Program (`SYS_execve` = 59)

```ailang
// execve(program_path, argv_ptr, envp_ptr)
rc = SystemCall(59, program_path, argv_ptr, envp_ptr)
```

Replaces the current process image with `program_path`. Does not return on success; returns `< 0` (`-errno`) on failure.

`argv_ptr` and `envp_ptr` point to NULL-terminated arrays of 64-bit `Address` pointers:
- `WRMEM_64(argv, 0, program_path)` — `argv[0]`
- `WRMEM_64(argv, 8, arg1)` — `argv[1]`
- `WRMEM_64(argv, 16, 0)` — `NULL` terminator

```ailang
// Build argv: ["/bin/ls", "-la", NULL] (requires LibraryImport.Arena)
argv = Allocate(24)
WRMEM_64(argv, 0, "/bin/ls")
WRMEM_64(argv, 8, "-la")
WRMEM_64(argv, 16, 0)

envp = Allocate(8)
WRMEM_64(envp, 0, 0)

SystemCall(59, "/bin/ls", argv, envp)
// Only reached if execve failed
err = "execve failed\n"
SystemCall(1, 2, err, StringLength(err))
ProcessExit(1)
```

---

### Sleep (`SYS_nanosleep` = 35)

Linux `nanosleep` takes a pointer to `struct timespec { int64 tv_sec; int64 tv_nsec; }` (16 bytes):

```ailang
Function.SleepSeconds {
    Input: seconds: Integer
    Output: Integer
    Body: {
        ts = Allocate(16)
        WRMEM_64(ts, 0, seconds)   // tv_sec
        WRMEM_64(ts, 8, 0)         // tv_nsec
        rc = SystemCall(35, ts, 0)
        Deallocate(ts, 16)
        ReturnValue(rc)
    }
}
```

---

## Pipes (IPC) (`SYS_pipe` = 22, `SYS_pipe2` = 293)

> **Width Warning (`int pipefd[2]`):** Linux `pipe(fds)` writes **two 32-bit integers** (8 bytes total), **not** two 64-bit integers! Read `read_fd` with `RDMEM_32(fds, 0)` and `write_fd` with `RDMEM_32(fds, 4)`.

```ailang
LibraryImport.Arena

SubRoutine.Main {
    Arena_Init()

    fds = Allocate(8)
    rc = SystemCall(22, fds)        // SYS_pipe
    IfCondition LessThan(rc, 0) ThenBlock: {
        ProcessExit(1)
    }

    read_fd  = RDMEM_32(fds, 0)
    write_fd = RDMEM_32(fds, 4)

    pid = SystemCall(57)            // SYS_fork
    IfCondition EqualTo(pid, 0) ThenBlock: {
        // Child: close read end, write message, close write end
        SystemCall(3, read_fd)
        msg = "hello from child\n"
        SystemCall(1, write_fd, msg, StringLength(msg))
        SystemCall(3, write_fd)
        ProcessExit(0)
    } ElseBlock: {
        // Parent: close write end, read message, wait for child
        SystemCall(3, write_fd)
        buf = Allocate(256)
        n = SystemCall(0, read_fd, buf, 255)
        IfCondition GreaterThan(n, 0) ThenBlock: {
            WRMEM_8(buf, n, 0)
            PrintMessage(buf)
        }
        SystemCall(3, read_fd)
        SystemCall(61, pid, 0, 0, 0)
        Deallocate(buf, 256)
    }

    Deallocate(fds, 8)
}

RunTask(Main)
```

---

## Common Linux x86-64 Syscall Table

| Operation | Number (`RAX`) | `RDI` | `RSI` | `RDX` | `R10` |
|-----------|----------------|-------|-------|-------|-------|
| `SYS_read` | `0` | `fd` | `buf` | `count` | — |
| `SYS_write` | `1` | `fd` | `buf` | `count` | — |
| `SYS_open` | `2` | `path` | `flags` | `mode` | — |
| `SYS_close` | `3` | `fd` | — | — | — |
| `SYS_mmap` | `9` | `addr` | `len` | `prot` | `flags` (`R8`=fd, `R9`=off) |
| `SYS_munmap` | `11` | `addr` | `len` | — | — |
| `SYS_pipe` | `22` | `int[2] *fds` | — | — | — |
| `SYS_nanosleep` | `35` | `timespec *req` | `timespec *rem` | — | — |
| `SYS_getpid` | `39` | — | — | — | — |
| `SYS_fork` | `57` | — | — | — | — |
| `SYS_execve` | `59` | `path` | `argv` | `envp` | — |
| `SYS_exit` (`Exit`) | `60` | `status` | — | — | — |
| `SYS_wait4` | `61` | `pid` | `int *status` | `options` | `rusage` |
| `SYS_kill` | `62` | `pid` | `sig` | — | — |
| `SYS_gettid` | `186` | — | — | — | — |
| `SYS_exit_group` (`ProcessExit`) | `231` | `status` | — | — | — |

---

## Platform Notes

- **Linux x86-64 (default):** `SystemCall(...)` emits the `SYSCALL` instruction directly with Linux register conventions (`RAX`, `RDI`, `RSI`, `RDX`, `R10`, `R8`, `R9`). Failed syscalls return negative `-errno` (`-1` to `-4095`).
- **Haiku x86-64 (`--haiku`):** Built-in compiler operations (`FileOpen`, `PrintMessage`, `Exit`, `ProcessExit`) route through `CSysDispatch` / `HaikuRT`. Raw Linux syscall numbers in `SystemCall(...)` are Linux-specific; Haiku user code uses `HaikuSyscall(...)` / `HaikuAnonMap(...)`.

---

## See Also

`Intro To Ailang Programming.md`,
`Memory Management Reference Manual.md`,
`Memory Access Guide (RDMEM & WRMEM).md`,
`LibraryImport.Arena` (`Librarys/Library.Arena.ailang`)

---

## Copyright

Copyright (c) 2025–2026 Sean Collins, 2 Paws Machine and Engineering.
Licensed under the Sean Collins Software License (SCSL).
