# AILang Quick Syntax Reference

## Program Structure & Entry Point

Executable code must live inside a `Function` or `SubRoutine` — only declarations (`LibraryImport`, `*Pool`, `Function`, `InlineFunction`, `SubRoutine`, `Debug`) and `RunTask(Main)` may appear at file scope.

```ailang
// Single-line comment (no /* ... */ block comments)

LibraryImport.Arena

SubRoutine.Main {
    x = 42                    // 64-bit signed integer
    text = "Hello"            // Null-terminated UTF-8 string
    flag = True               // Boolean literal (True = 1, False = 0)
    empty = Null              // Null literal (0)

    PrintMessage(text)
    PrintMessage(" ")
    PrintNumber(x)
    PrintMessage("\n")
}

RunTask(Main)
```

## Console Output

```ailang
PrintMessage("text\n")    // Print string (alias: PrintString)
PrintNumber(value)        // Print signed 64-bit integer
PrintHex(value)           // Print 0x-prefixed hex value
PrintChar(65)             // Print single ASCII byte ('A')
```

## Operators (Named Primitives & Parenthesized Infix)

Every binary infix expression must be wrapped in its own parentheses `(lhs op rhs)`.

### Arithmetic

```ailang
Add(a, b)                 // (a + b)
Subtract(a, b)            // (a - b)
Multiply(a, b)            // (a * b)
Divide(a, b)              // (a / b)  — truncates toward zero
Modulo(a, b)              // (a % b)
Power(a, b)               // (a ^ b)  — exponentiation, NOT bitwise XOR!
```

### Comparison (return `1` or `0`)

```ailang
EqualTo(a, b)             // (a == b)
NotEqual(a, b)            // (a != b)
GreaterThan(a, b)         // (a > b)
LessThan(a, b)            // (a < b)
GreaterEqual(a, b)        // (a >= b)
LessEqual(a, b)           // (a <= b)
```

### Logical & Bitwise

```ailang
And(a, b)                 // (a && b) — short-circuit
Or(a, b)                  // (a || b) — short-circuit
Not(a)                    // (!a)

BitwiseAnd(a, b)          // (a & b)
BitwiseOr(a, b)           // (a | b)
BitwiseXor(a, b)          // Function form only (no infix symbol)
BitwiseNot(a)             // (~a)
LeftShift(a, n)           // (a << n)
RightShift(a, n)          // (a >> n) — logical right shift (SHR, zero-fill)
```

## Control Flow

### If-Then-Else (colons after `ThenBlock` and `ElseBlock` are required)

```ailang
IfCondition GreaterThan(x, 0) ThenBlock: {
    PrintMessage("positive\n")
} ElseBlock: {
    PrintMessage("zero or negative\n")
}
```

### While Loop

```ailang
i = 0
WhileLoop LessThan(i, 10) {
    IfCondition EqualTo(i, 5) ThenBlock: {
        i = Add(i, 1)
        ContinueLoop          // Skip to next iteration
    }
    IfCondition EqualTo(i, 8) ThenBlock: {
        BreakLoop             // Exit loop (alias: ExitLoop)
    }
    i = Add(i, 1)
}
```

### Multi-Way Dispatch (`Branch` / `Case` / `Default`)

```ailang
Branch op_code {
    Case 1: {
        PrintMessage("one\n")
    }
    Case 2: {
        PrintMessage("two\n")
    }
    Default: {
        PrintMessage("other\n")
    }
}
```

### ForEach (`ForEvery` — builtin `ArrayCreate` arrays only)

```ailang
arr = ArrayCreate(3)
ArraySet(arr, 0, 10)
ArraySet(arr, 1, 20)
ArraySet(arr, 2, 30)

ForEvery item in arr {
    PrintNumber(item)
    PrintMessage("\n")
}
ArrayDestroy(arr)
```

> **Note:** `ForEvery` iterates builtin `ArrayCreate(n)` buffers (`[len][elem0]...`), **not** `LibraryImport.Arrays` (`Array.Create`) dynamic arrays. For `Array.Create`, use `WhileLoop` with `Array.Size` and `Array.Get`.

## Functions & SubRoutines

### Define & Call Function (max 6 `Input:` parameters)

```ailang
Function.Math.ClampHigh {
    Input: value: Integer
    Input: limit: Integer
    Output: Integer
    Body: {
        IfCondition GreaterThan(value, limit) ThenBlock: {
            ReturnValue(limit)
        }
        ReturnValue(value)
    }
}

// Inside a Function or SubRoutine:
clamped = Math.ClampHigh(120, 100)
```

### Define & Call SubRoutine (0 parameters)

```ailang
SubRoutine.Worker.Step {
    PrintMessage("step\n")
}

// Call with bare identifier (NOT a string literal):
RunTask(Worker.Step)
```

## Strings & Conversions

```ailang
len = StringLength(str)              // Byte length before NUL
joined = StringConcat(str1, str2)    // Concatenate -> new string
same = StringEquals(str1, str2)      // 1 if equal, 0 otherwise
cmp = StringCompare(str1, str2)      // <0, 0, or >0

s = NumberToString(42)               // 42 -> "42"
n = StringToNumber("42")             // "42" -> 42 (also supports "0x2A")
```

> String helpers that allocate via the arena (`StringSubstring`, `StringTrim`, `StringToUpper`, `StringToLower`, `StringFromChar`, 1-arg `StringCopy`) require `LibraryImport.Arena`.

## Memory Pools & Raw Memory

### Global State (`FixedPool`)

```ailang
FixedPool.AppState {
    "counter": Initialize=0, CanChange=True
    "version": Initialize=1, CanChange=False
}

// Access from any Function or SubRoutine:
val = AppState.counter
AppState.counter = Add(val, 1)
```

### Heap Structs (`LinkagePool` — requires `LibraryImport.Arena` for `AllocateLinkage`)

```ailang
LinkagePool.Node {
    "value": Initialize=0, CanChange=True
    "next": PointerTo=LinkagePool.Node
}

node = AllocateLinkage(LinkagePool.Node)
node@value = 99
FreeLinkage(node, LinkagePool.Node)
```

### Width-Explicit Memory Access (`RDMEM_*` & `WRMEM_*`)

```ailang
buf = Allocate(16)                   // Requires LibraryImport.Arena
WRMEM_64(buf, 0, 12345)              // Write 8 bytes at buf + 0
WRMEM_8(buf, 8, 65)                  // Write 1 byte at buf + 8
x = RDMEM_64(buf, 0)                 // Read 8 bytes
b = RDMEM_8(buf, 8)                  // Read unsigned byte (0..255)
Deallocate(buf, 16)
```

## File I/O

```ailang
WriteTextFile("/tmp/out.txt", "content\n")   // Create/overwrite text file
exists = FileExists("/tmp/out.txt")          // 1 if exists, 0 otherwise
content = ReadTextFile("/tmp/out.txt")       // Returns mmap'd NUL-terminated string (0 on error)
```

## Error Handling & Program Exit

AILang does **not** use runtime exceptions — functions return status codes (`0` / `-1` / `Null`) checked with `IfCondition`:

```ailang
IfCondition EqualTo(content, Null) ThenBlock: {
    PrintMessage("Failed to read file\n")
    Exit(1)                                  // sys_exit(1); ProcessExit(1) for exit_group
}
HaltProgram()                                // Clean exit with code 0
```

## Debug & Performance Features

```ailang
DebugAssert(GreaterThan(x, 0), "x must be positive")   // Active with -D / -D1..4
Debug("trace", level=1) {
    PrintNumber(x)
}
DebugMemory.Dump(buf, 16, "buf")                       // Active with -D3 / -D4
DebugBreak                                             // Emits INT3 with -D4

DebugPerf.Start("loop")                                // Active with -P
DebugPerf.End("loop")
```

## Type Reference

| Type | Description | Example |
|------|-------------|---------|
| `Integer` | 64-bit signed integer (`Int64`) | `42`, `-100`, `0xFF`, `0b1010` |
| `Address` | 64-bit memory pointer | `buf`, `Null` (`0`) |
| `Text` | Null-terminated UTF-8 string pointer | `"Hello"` |
| `Boolean` | Boolean value (`1` or `0` in 64-bit register) | `True`, `False` |
| `LinkagePool.T` | Typed pointer to `LinkagePool` struct `T` | `node` (`node@field`) |

> **Floating-Point Note:** Decimal literals like `3.14` are **not** parsed as IEEE-754 floats on x86-64 (they truncate at `.`). Pass floats as 64-bit IEEE-754 hex bit patterns (e.g. `0x400921FB54442D18`) or convert integers with `Float_FromInt(n)`.

## Compile & Run

```bash
# Compile to default output binary (./a.out)
./ailang.x program.ailang
./a.out

# Compile to an explicit output binary (positional 2nd arg — there is no -o flag)
./ailang.x program.ailang program.x
./program.x

# Compile with assertions (-D / -D1..4), perf counters (-P), or tree-shaking (-TS)
./ailang.x -D program.ailang program.x
./ailang.x -P -TS program.ailang program.x
```
