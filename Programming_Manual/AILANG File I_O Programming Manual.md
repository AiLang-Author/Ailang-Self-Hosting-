# AILANG File I/O Programming Manual

## Table of Contents
1. [Overview](#overview)
2. [File Writing Operations](#file-writing-operations)
3. [File Reading Operations](#file-reading-operations)
4. [File System Queries](#file-system-queries)
5. [Low-Level File Descriptor Operations](#low-level-file-descriptor-operations)
6. [Examples and Patterns](#examples-and-patterns)
7. [Error Handling](#error-handling)
8. [Performance Considerations](#performance-considerations)

## Overview

AILANG provides built-in file I/O compiler primitives (`Librarys/Compiler/Compile/Library.CCompileFile.ailang`) that lower directly to Linux/Haiku system calls.

### Supported File Operations
- **High-Level File Writing**: `WriteTextFile(filename, content)` *(note: `AppendTextFile` is not a builtin — use `FileOpen` with `O_WRONLY|O_CREAT|O_APPEND` = `1089` + `FileWrite`)*
- **High-Level File Reading**:
  - `ReadTextFile(filename)` — auto-allocates (`mmap`) a NUL-terminated buffer and returns its address (`0` on error)
  - `ReadTextFile(filename, buffer, max_bytes)` — reads into a caller-supplied buffer and returns `bytes_read` (`< 0` on error)
  - `ReadBinaryFile(filename, buffer, max_bytes)` — opens, reads up to `max_bytes` into `buffer`, closes, and returns `bytes_read` (`-1` on error)
- **File Queries**:
  - `FileExists(filename)` — returns `1` if accessible, `0` otherwise
  - `FileGetSize(fd)` (alias `GetFileSize(fd)`) — returns byte size of an open file descriptor `fd`
- **Low-Level Descriptor I/O**:
  - `FileOpen(path [, flags [, mode]])` (alias `OpenFile`)
  - `FileRead(fd, buffer, count)`
  - `FileWrite(fd, buffer, count)` (alias `WriteBinaryFile(fd, buffer, count)`)
  - `FileSeek(fd, offset, whence)`
  - `FileClose(fd)` (alias `CloseFile`)

---

## File Writing Operations

### `WriteTextFile`

Creates or overwrites a text file (`O_WRONLY | O_CREAT | O_TRUNC`, mode `0644`):

```ailang
bytes_written = WriteTextFile(filename, content)
```

**Parameters:**
- **filename**: NUL-terminated file path (`Address` / string literal)
- **content**: NUL-terminated text string to write

**Examples:**

```ailang
LibraryImport.Arena

SubRoutine.Main {
    Arena_Init()

    // Basic literal usage
    WriteTextFile("output.txt", "Hello, AILANG!\n")

    // With variables
    filename = "data.txt"
    message = "Processing complete\n"
    WriteTextFile(filename, message)

    // Dynamic filename generation
    counter = 42
    num_str = NumberToString(counter)
    prefix  = StringConcat("file_", num_str)
    fname   = StringConcat(prefix, ".txt")
    WriteTextFile(fname, "Generated content\n")

    // Empty file creation
    WriteTextFile("empty.txt", "")
}

RunTask(Main)
```

---

## File Reading Operations

### `ReadTextFile(filename)` (Auto-Allocated)

Opens `filename`, determines its size with `lseek`, allocates a buffer of `size + 1` bytes via `mmap`, reads the entire file, NUL-terminates it, closes the descriptor, and returns the buffer pointer (`0` on failure):

```ailang
content = ReadTextFile("config.txt")
IfCondition EqualTo(content, 0) ThenBlock: {
    PrintMessage("Failed to read config.txt\n")
} ElseBlock: {
    PrintMessage(content)
}
```

### `ReadTextFile(filename, buffer, max_bytes)` & `ReadBinaryFile(filename, buffer, max_bytes)`

Reads up to `max_bytes` into a caller-allocated buffer and returns the number of bytes read (`< 0` on error):

```ailang
LibraryImport.Arena

SubRoutine.Main {
    Arena_Init()
    buf = Allocate(4096)
    n = ReadTextFile("input.txt", buf, 4095)
    IfCondition GreaterEqual(n, 0) ThenBlock: {
        WRMEM_8(buf, n, 0)   // NUL-terminate
        PrintMessage(buf)
    }
    Deallocate(buf, 4096)
}

RunTask(Main)
```

---

## File System Queries

### `FileExists`

Checks whether a path exists (`sys_access` with `F_OK`):

```ailang
exists = FileExists("config.txt")
IfCondition EqualTo(exists, 1) ThenBlock: {
    PrintMessage("Config file found\n")
} ElseBlock: {
    PrintMessage("Config file missing\n")
}
```

### `FileGetSize` / `GetFileSize`

Returns the size in bytes of an **open file descriptor** `fd` (using `lseek` to `SEEK_END` and restoring offset 0):

```ailang
fd = FileOpen("report.txt", 0, 0)
IfCondition GreaterEqual(fd, 0) ThenBlock: {
    size = FileGetSize(fd)
    PrintNumber(size)
    PrintMessage(" bytes\n")
    FileClose(fd)
}
```

---

## Low-Level File Descriptor Operations

For streaming reads, binary appends, or random access, use the descriptor primitives:

| Primitive | Signature | Notes |
|-----------|-----------|-------|
| `FileOpen` / `OpenFile` | `FileOpen(path [, flags=0 [, mode=420]])` | Returns `fd` (`< 0` on error). Linux flags: `0` = `O_RDONLY`, `1` = `O_WRONLY`, `2` = `O_RDWR`, `65` = `O_WRONLY\|O_CREAT`, `577` = `O_WRONLY\|O_CREAT\|O_TRUNC`, `1089` = `O_WRONLY\|O_CREAT\|O_APPEND` |
| `FileRead` | `FileRead(fd, buf, count)` | Returns `bytes_read` (`0` on EOF, `< 0` on error) |
| `FileWrite` / `WriteBinaryFile` | `FileWrite(fd, buf, count)` | Writes `count` bytes from `buf` to open `fd`; returns `bytes_written` |
| `FileSeek` | `FileSeek(fd, offset, whence)` | `whence`: `0` = `SEEK_SET`, `1` = `SEEK_CUR`, `2` = `SEEK_END` |
| `FileClose` / `CloseFile` | `FileClose(fd)` | Closes `fd` |

### Appending to a File

Because `WriteTextFile` truncates the target file, append by opening with `O_WRONLY | O_CREAT | O_APPEND` (`1089` on Linux x86-64):

```ailang
Function.AppendLine {
    Input: path: Address
    Input: line: Address
    Output: Integer
    Body: {
        fd = FileOpen(path, 1089, 420)   // O_WRONLY|O_CREAT|O_APPEND, 0644
        IfCondition LessThan(fd, 0) ThenBlock: {
            ReturnValue(-1)
        }
        len = StringLength(line)
        written = FileWrite(fd, line, len)
        FileClose(fd)
        ReturnValue(written)
    }
}
```

---

## Examples and Patterns

### Pattern 1: Backup Before Overwrite

```ailang
Function.BackupAndWrite {
    Input: path: Address
    Input: new_content: Address
    Output: Integer
    Body: {
        IfCondition EqualTo(FileExists(path), 1) ThenBlock: {
            old_data = ReadTextFile(path)
            IfCondition NotEqual(old_data, 0) ThenBlock: {
                bak_path = StringConcat(path, ".bak")
                WriteTextFile(bak_path, old_data)
            }
        }
        WriteTextFile(path, new_content)
        ReturnValue(FileExists(path))
    }
}
```

### Pattern 2: Log File Generation (Appending Entries)

```ailang
Function.Log.WriteEntry {
    Input: level: Address
    Input: message: Address
    Output: Integer
    Body: {
        head = StringConcat("[", level)
        head = StringConcat(head, "] ")
        body = StringConcat(head, message)
        line = StringConcat(body, "\n")

        // Open in append mode (1089 = O_WRONLY|O_CREAT|O_APPEND)
        fd = FileOpen("application.log", 1089, 420)
        IfCondition LessThan(fd, 0) ThenBlock: {
            ReturnValue(0)
        }
        FileWrite(fd, line, StringLength(line))
        FileClose(fd)
        ReturnValue(1)
    }
}
```

### Pattern 3: Configuration File Bootstrap

```ailang
SubRoutine.EnsureConfig {
    config_file = "app.conf"
    IfCondition EqualTo(FileExists(config_file), 0) ThenBlock: {
        c1 = "debug=false\n"
        c2 = StringConcat(c1, "max_users=100\n")
        c3 = StringConcat(c2, "timeout=30\n")
        WriteTextFile(config_file, c3)
        PrintMessage("Created default configuration file\n")
    } ElseBlock: {
        PrintMessage("Using existing configuration file\n")
    }
}
```

### Pattern 4: Safe File Write with Verification

```ailang
Function.Safe.WriteFile {
    Input: path: Address
    Input: data: Address
    Output: Integer
    Body: {
        written = WriteTextFile(path, data)
        IfCondition LessThan(written, 0) ThenBlock: {
            PrintMessage("File write failed: ")
            PrintMessage(path)
            PrintMessage("\n")
            ReturnValue(0)
        }
        IfCondition EqualTo(FileExists(path), 1) ThenBlock: {
            ReturnValue(1)
        } ElseBlock: {
            ReturnValue(0)
        }
    }
}
```

---

## Error Handling & Best Practices

1. **Check Return Values**:
   - `FileOpen` / `FileRead` / `FileWrite` / `WriteTextFile` return negative values (`< 0`) on syscall error.
   - 1-argument `ReadTextFile(path)` returns `0` (`Null`) on error.
2. **Import `LibraryImport.Arena` When Building Paths/Strings**:
   - Functions like `StringSubstring` and `StringTrim` (and `Allocate`/`Deallocate`) require `LibraryImport.Arena` and `Arena_Init()`.
3. **Always Pair `FileOpen` with `FileClose`**:
   - Avoid leaking file descriptors in long-running loops.

---

## Compiler Implementation Notes

All file I/O builtins are lowered directly in `Librarys/Compiler/Compile/Library.CCompileFile.ailang` via `Library.CSysDispatch.ailang`:
- `WriteTextFile`: `Sys_Open` (`O_WRONLY|O_CREAT|O_TRUNC`, mode `420` = `0644`), inline strlen scan, `Sys_Write`, `Sys_Close`.
- `ReadTextFile(filename)`: `Sys_Open` (`O_RDONLY`), `Sys_Lseek` (`SEEK_END` then `SEEK_SET`), anonymous `Sys_Mmap` (`size + 1`), `Sys_Read`, NUL-termination byte write, `Sys_Close`.
- `FileExists`: `Sys_Access` (`F_OK = 0`), converts `0` return to `1` (exists) and non-zero to `0`.
