# AILang — Language Introduction

## What is AILang?

AILang is a compiled, statically-structured systems programming language that targets x86-64 Linux. It compiles directly to native machine code with no runtime, no garbage collector, and no virtual machine. Programs run as standalone ELF executables.

AILang is designed to be:
- **Readable by humans and AI** — explicit, unambiguous syntax with no operator overloading
- **Systems capable** — direct syscall access, manual memory control, pointer arithmetic
- **Safe by design** — ambiguous operators are excluded by philosophy, not accident
- **Self-hosting** — the AILang compiler is written in AILang

---

## How AILang Differs from C / C++ / Python

### No implicit anything

C lets you write `i++`, `*p++`, `a[i++]` — expressions with implicit side effects and order-of-evaluation ambiguity. AILang requires every operation to be explicit:

```ailang
// AILang — always explicit
i = Add(i, 1)
// or parenthesized infix:
i = (i + 1)
```

There is no `++`, no `--`, no `,` operator, no implicit type promotion, no implicit string-to-number coercion.

### Named operators are first-class

In C, `+` is an operator and `add()` is a function call. In AILang they are the same thing. `Add(a, b)` and `(a + b)` produce identical code. The function form is always available. This matters because:

- You can grep for `Multiply` and find every multiplication in a codebase
- No operator overloading confusion
- No "what does `+` mean for this type" ambiguity

### No operator precedence surprises

AILang infix requires explicit parentheses. There is no precedence table to memorize:

```ailang
// This is a syntax error in AILang:
result = a + b * c

// This is correct — intent is unambiguous:
result = (a + (b * c))
result = ((a + b) * c)
```

You always know exactly what order things evaluate in.

### `^` means Power, not XOR

In C, `^` is bitwise XOR. In AILang, `^` is exponentiation — the mathematical meaning. XOR has no infix operator; use `BitwiseXor(a, b)`. This is documented in the operators reference and is intentional.

### No pointers-as-arrays confusion

C arrays decay to pointers, `a[i]` is `*(a + i)`, pointer arithmetic is implicit. In AILang, pointer arithmetic is explicit:

```ailang
// Access element i of an 8-byte-stride array
offset = Multiply(i, 8)
element = RDMEM_64(base_ptr, offset)
```

Verbose? Yes. Ambiguous? Never.

### Functions vs SubRoutines

AILang distinguishes functions (return a value) from subroutines (no return value). This is explicit in the definition, not inferred:

```ailang
// Function — has Output and ReturnValue
Function.Math.Square {
    Input:  n: Integer
    Output: Integer
    Body: {
        ReturnValue(Multiply(n, n))
    }
}

// SubRoutine — no Output, no ReturnValue
SubRoutine.Logger.PrintStatus {
    PrintMessage("Status: OK")
}
```

Calling them is also explicit:

```ailang
result = Math.Square(5)   // Function call — value captured
RunTask(Logger.PrintStatus)  // SubRoutine call — no value
```

This makes it impossible to accidentally discard a return value or accidentally use a void function as an expression.

### No header files, no forward declarations

AILang uses `LibraryImport` for dependencies. The compiler resolves everything. There is no separation of declaration from definition:

```ailang
LibraryImport.Arena
LibraryImport.Regex_Thompson
```

### Memory is explicit, not hidden

There is no `new`/`delete`, no `malloc`/`free`, no garbage collector. Memory allocation and deallocation are explicit primitives:

```ailang
buf = Allocate(1024)
// ... use buf ...
Deallocate(buf, 1024)
```

The size passed to `Deallocate` must match `Allocate`. Passing the wrong size routes to the wrong slab and corrupts the allocator. This is intentional — it forces you to track sizes.

### Global state lives in FixedPools

AILang has no global variables in the C sense. Global state is declared in named `FixedPool` blocks:

```ailang
FixedPool.Config {
    "buffer_size": Initialize=4096
    "max_retries": Initialize=3
}
```

Accessed as `Config.buffer_size`. This makes global state explicit, namespaced, and greppable. R15 is reserved for the pool table — never modify R15 in user code.

---

## Program Structure

Every AILang program follows this structure:

```ailang
// 1. Library imports
LibraryImport.Arena

// 2. Global state pools
FixedPool.AppConfig {
    "port": Initialize=8080, CanChange=True
}

// 3. Function and subroutine definitions
Function.Net.ParsePort {
    Input:  s: Address
    Output: Integer
    Body: {
        ReturnValue(StringToNumber(s))
    }
}

// 4. Entry point
SubRoutine.Main {
    Arena_Init()
    port = Net.ParsePort("9000")
    AppConfig.port = port
    PrintNumber(AppConfig.port)
    PrintMessage("\n")
}

// 5. Run the entry point
RunTask(Main)
```

`RunTask(Main)` at the bottom is the program entry. There is no implicit `main()`.

That `RunTask` is the only executable statement allowed at file scope, and only in the main source file. Everything else at the top of a file must be a declaration: `LibraryImport`, `Import`, pools (`FixedPool`, `LinkagePool`), `Function`, `InlineFunction`, `SubRoutine`, or `Debug`. Assignments, `PrintMessage`, `IfCondition`, and other statements at file scope are rejected as semantic errors (they would execute in `_start` with no stack frame). Library files must not contain `RunTask` at all — imported sources are concatenated into the consumer, so a library `RunTask` becomes every importer's startup. Put driver logic in `SubRoutine.Main`.

---

## Type System

AILang values occupy 64-bit registers with two primary runtime representations:

| Type | Size | Description |
|------|------|-------------|
| `Integer` | 64-bit signed | All integers (`Int64`), -2⁶³ to 2⁶³-1 |
| `Address` | 64-bit unsigned | Pointer / memory address (`Null` = `0`) |

Strings (`Text`) are `Address` values pointing to NUL-terminated byte sequences. Booleans (`Boolean`) are 64-bit `Integer` values at runtime — `1` (`True`) is true, `0` (`False`) is false (note: capitalized `True`, `False`, `Null`, `Boolean`, and `Text` are keywords; lowercase `bool`, `true`, and `false` are not).

---

## Control Flow

### Conditional

```ailang
IfCondition GreaterThan(x, 0) ThenBlock: {
    PrintMessage("positive")
} ElseBlock: {
    PrintMessage("non-positive")
}
```

`ElseBlock` is optional. There is no `else if` — nest another `IfCondition` inside the `ElseBlock`.

### Loop

```ailang
i = 0
WhileLoop LessThan(i, 10) {
    PrintNumber(i)
    i = Add(i, 1)
}
```

`BreakLoop` exits the loop. `ContinueLoop` skips to the next iteration.

### Branch (switch/case)

```ailang
Branch strategy {
    Case 0: { PrintMessage("empty") }
    Case 1: { PrintMessage("whole line") }
    Case 7: { hit = Match_LiteralBM(line, line_len, pi) }
    Default: { PrintMessage("fallback") }
}
```

`Branch` dispatches on a value with optional `Default:` fallback. No fallthrough — each case is its own block. Dense integer cases (`0..63`) lower to a jump table; sparse integer literals lower to `CMP + JE` chains.

---

## Memory Model

```
High addresses
┌─────────────────┐
│     Stack       │  ← Local variables, function frames (RBP/RSP)
├─────────────────┤
│     Heap        │  ← Allocate() / Arena slabs
├─────────────────┤
│   Pool Table    │  ← R15 — FixedPool variables
├─────────────────┤
│  Data Section   │  ← String literals, constants
├─────────────────┤
│  Code Section   │  ← Compiled machine code
└─────────────────┘
Low addresses
```

**R15 is reserved.** The compiler uses R15 as the pool table base pointer. Never write to R15 in inline assembly or syscall wrappers.

---

## Compilation

```bash
# Compile to default executable (./a.out)
./ailang.x program.ailang
./a.out

# Or specify an explicit output path as the second positional argument
./ailang.x program.ailang program.x
./program.x
```

Programs produce a single ELF64 executable with no shared library dependencies beyond the Linux kernel syscall interface.

---

## What AILang Does Not Have

These are intentional omissions, not missing features:

| Missing | Why |
|---------|-----|
| `++` / `--` | Pre/post ambiguity, UB in expressions |
| Implicit type coercion | Every conversion is explicit |
| Operator overloading | `+` always means integer addition |
| Exceptions / try-catch | Errors are return values |
| Garbage collector | Memory ownership is explicit |
| Header files | `LibraryImport` handles dependencies |
| Preprocessor macros | No text substitution |
| Undefined behavior | Every operation has defined semantics |
| `goto` | Use `BreakLoop` / `ContinueLoop` / `ReturnValue` |

---

## Conventions

- **Naming:** `Function.Module.Name`, `SubRoutine.Module.Name`, `FixedPool.Name`
- **Pools:** `Pool.field` access — always namespaced
- **Addresses:** Treated as unsigned 64-bit integers in arithmetic
- **NUL strings:** All string `Address` values point to NUL-terminated byte arrays
- **Error returns:** Functions return `-1` or `0` on failure by convention
- **File extensions:** `.ailang`

---

## Demo Programs & Teaching Examples

The `Demo Programs/programs/` directory contains 130+ progressive, numbered teaching examples — from `001_hello_world.ailang` through advanced recursion, error handling with `Result`/`Option`, classic algorithms (Tower of Hanoi, fast exponentiation), and AILang-specific control-flow idioms (`Fork` + `Branch` combinatorial decision trees).

**Master index + recommended clean teaching curriculum:**

`Demo Programs/DEMO_PROGRAMS_TEACHING_INDEX.md`

These are the best way to learn the language by reading real, small, focused programs in order.

## See Also

`Ailang Operator's Refrence Guide.md`,
`LibraryImport.Arena` (`Librarys/Library.Arena.ailang`),
`LibraryImport.StringUtils` (`Librarys/Library.StringUtils.ailang`),
`LibraryImport.Regex_Thompson` (`Librarys/Library.Regex_Thompson.ailang`),
`Memory Management Reference Manual.md`,
`Demo Programs/DEMO_PROGRAMS_TEACHING_INDEX.md` (the full progressive curriculum)

---

## Copyright

Copyright (c) 2025–2026 Sean Collins, 2 Paws Machine and Engineering.
Licensed under the Sean Collins Software License (SCSL).
