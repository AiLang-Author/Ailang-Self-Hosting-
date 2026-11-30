# AILANG Flow Control Programming Manual v2.0

## Table of Contents
1. [Overview](#overview)
2. [Syntax Consistency](#syntax-consistency)
3. [Conditional Statements](#conditional-statements)
4. [Loop Constructs](#loop-constructs)
5. [Advanced Flow Control](#advanced-flow-control)
6. [Examples and Patterns](#examples-and-patterns)
7. [Implementation Status](#implementation-status)
8. [Performance Considerations](#performance-considerations)
9. [Test Coverage](#test-coverage)

## Overview

AILANG provides a comprehensive set of flow control constructs with a focus on **consistency, clarity, and flat structure**. All flow control statements follow predictable patterns to minimize cognitive load and parsing complexity.

### Core Design Principles
- **Flat Structure**: Minimize nesting, no unnecessary wrapper blocks
- **Consistent Syntax**: All control structures follow similar patterns
- **Clear Semantics**: Obvious behavior from syntax alone
- **Efficient Compilation**: Direct mapping to assembly jumps

## Syntax Consistency

### The Universal Pattern

All flow control in AILANG follows these patterns:

**Simple Blocks** (single path):
```ailang
ControlStructure condition {
    // statements
}
```

**Labeled Blocks** (multiple paths):
```ailang
ControlStructure condition LabelA: {
    // path A statements
} LabelB: {
    // path B statements
}
```

### No Special Cases
Unlike many languages, AILANG maintains consistency:
- No `then` keyword inconsistencies
- No `do-while` vs `while` differences  
- No statement vs expression confusion
- All blocks use braces, no single-statement shortcuts

## Conditional Statements

### IfCondition Statement

The fundamental conditional construct:

```ailang
IfCondition condition ThenBlock: {
    // executed if condition is true
} ElseBlock: {
    // executed if condition is false
}
```

**Condition Types Supported:**
- **Function Calls**: `LessThan(x, y)`, `EqualTo(a, b)`, `GreaterThan(i, j)`
- **Variables**: `flag`, `isRunning`, `status`
- **Boolean Literals**: `True`, `False`
- **Numeric Values**: `0` (false), non-zero (true)

**Examples:**

```ailang
// Simple if
IfCondition GreaterThan(score, 90) ThenBlock: {
    PrintMessage("Excellent!")
}

// If-else (use StringEquals for string content, EqualTo for integers/addresses)
IfCondition StringEquals(status, "active") ThenBlock: {
    ProcessRequest()
} ElseBlock: {
    PrintMessage("Account inactive")
}

// Nested conditions
IfCondition NotEqual(user, 0) ThenBlock: {
    IfCondition HasPermission(user, "admin") ThenBlock: {
        GrantAccess()
    } ElseBlock: {
        PrintMessage("Insufficient privileges")
    }
}
```

### Fork Construct

Binary branching with mandatory true/false paths:

```ailang
Fork condition TrueBlock: {
    // executed when condition is true
} FalseBlock: {
    // executed when condition is false
}
```

Note: Both blocks are required - this enforces complete logic handling.

**Example:**
```ailang
Fork IsValid(input) TrueBlock: {
    ProcessInput(input)
    status = "success"
} FalseBlock: {
    LogError("Invalid input")
    status = "failed"
}
```

### Branch Construct (Multi-way)

Pattern matching with multiple cases:

```ailang
Branch expression {
    Case value1: {
        // statements for value1
    }
    Case value2: {
        // statements for value2
    }
    Default: {
        // default statements
    }
}
```

**Example:**
```ailang
Branch operation_code {
    Case 1: {
        result = Add(a, b)
    }
    Case 2: {
        result = Subtract(a, b)
    }
    Case 3: {
        result = Multiply(a, b)
    }
    Default: {
        result = 0
        PrintMessage("Unknown operation")
    }
}
```

## Loop Constructs

### WhileLoop

The primary iteration construct with simple, flat syntax:

```ailang
WhileLoop condition {
    // loop body - no Body: wrapper needed!
}
```

**Examples:**

```ailang
// Count to 10
i = 0
WhileLoop LessThan(i, 10) {
    PrintNumber(i)
    i = Add(i, 1)
}

// Process until done
done = False
WhileLoop Not(done) {
    result = ProcessNext()
    IfCondition StringEquals(result, "complete") ThenBlock: {
        done = True
    }
}

// Nested loops
row = 0
WhileLoop LessThan(row, height) {
    col = 0
    WhileLoop LessThan(col, width) {
        ProcessCell(row, col)
        col = Add(col, 1)
    }
    row = Add(row, 1)
}
```

### ForEvery (Built-In `ArrayCreate` Iteration)

Iterate over arrays allocated with the compiler builtin `ArrayCreate(count)`:

```ailang
ForEvery item in arr {
    // process each item
}
```

> **Important Constraint:** On x86-64, `ForEvery` expects the memory layout of built-in `ArrayCreate(n)` buffers (`[length: 8][elem0: 8][elem1: 8]...`). Do **not** pass a `LibraryImport.Arrays` (`Array.Create`) handle to `ForEvery` — `Array.Create` uses a 32-byte struct header (`[magic][capacity][size][data_ptr]`) and must be iterated with a `WhileLoop` using `Array.Size(a)` and `Array.Get(a, i)`.

**Example:**
```ailang
active_users = ArrayCreate(3)
ArraySet(active_users, 0, 101)
ArraySet(active_users, 1, 102)
ArraySet(active_users, 2, 103)

ForEvery user_id in active_users {
    SendNotification(user_id)
    UpdateLastSeen(user_id)
}
ArrayDestroy(active_users)
```

### Loop Control (`BreakLoop` and `ContinueLoop`)

`BreakLoop` (alias `ExitLoop`) and `ContinueLoop` are built directly into the compiler:

**`BreakLoop` Example:**
```ailang
i = 0
WhileLoop LessThan(i, 100) {
    IfCondition EqualTo(ArrayGet(data, i), target) ThenBlock: {
        PrintMessage("Found!\n")
        BreakLoop
    }
    i = Add(i, 1)
}
```

**`ContinueLoop` Example:**
```ailang
i = 0
WhileLoop LessThan(i, 10) {
    i = Add(i, 1)
    // Skip even numbers
    IfCondition EqualTo(Modulo(i, 2), 0) ThenBlock: {
        ContinueLoop
    }
    ProcessOdd(i)
}
```

*(For exiting multiple nested loops at once, use a boolean flag in the outer loop condition such as `WhileLoop And(LessThan(i, 100), should_continue)`.)*

## Advanced Flow Control

### Try-Catch Syntax *(Parser Stub — No Runtime Exceptions)*

> **Warning:** While `TryBlock:` / `CatchError:` / `FinallyBlock:` is accepted by the parser, the x86-64 code generator (`CompileStmt_Try` in `Library.CCompileStmt.ailang`) does **not** implement runtime exceptions or error throwing. It executes `TryBlock`, **unconditionally jumps over `CatchError`**, and runs `FinallyBlock`. Always use explicit return codes (`0` / `-1`) and `IfCondition` for real error handling.

```ailang
// Parser syntax (note colons after TryBlock, CatchError, and FinallyBlock):
TryBlock: {
    result = DangerousOperation()
} CatchError: {
    // WARNING: Unreachable in current x86-64 codegen
    result = -1
} FinallyBlock: {
    CloseResources()
}
```

### EveryInterval *(Reserved Keyword — Not Implemented)*

> **Compiler Status:** `EveryInterval` exists in the keyword table as a reserved token, **but has no parser or codegen implementation** in `./ailang.x`. For periodic execution, use a `WhileLoop` with `SystemCall(35, timespec_ptr, 0)` (`SYS_nanosleep`) or `Thread_Sleep(ms)` from `LibraryImport.ThreadTrampoline`.

## Examples and Patterns

### Pattern 1: State Machine

`Branch` compares 64-bit integer values, so represent states as integer constants in a `FixedPool`:

```ailang
FixedPool.States {
    "INIT":       Initialize=0
    "READY":      Initialize=1
    "PROCESSING": Initialize=2
    "COMPLETE":   Initialize=3
    "ERROR":      Initialize=4
}

SubRoutine.RunStateMachine {
    state = States.INIT
    running = True

    WhileLoop running {
        Branch state {
            Case 0: {
                Initialize()
                state = States.READY
            }
            Case 1: {
                input = GetInput()
                IfCondition NotEqual(input, 0) ThenBlock: {
                    state = States.PROCESSING
                }
            }
            Case 2: {
                result = Process()
                IfCondition Success(result) ThenBlock: {
                    state = States.COMPLETE
                } ElseBlock: {
                    state = States.ERROR
                }
            }
            Case 3: {
                PrintMessage("Success!\n")
                running = False
            }
            Case 4: {
                PrintMessage("Failed!\n")
                running = False
            }
            Default: {
                PrintMessage("Unknown state\n")
                running = False
            }
        }
    }
}
```

### Pattern 2: Retry Logic

```ailang
max_retries = 3
retry_count = 0
success = False

WhileLoop And(LessThan(retry_count, max_retries), Not(success)) {
    result = AttemptOperation()
    
    IfCondition StringEquals(result, "OK") ThenBlock: {
        success = True
        PrintMessage("Operation succeeded")
    } ElseBlock: {
        retry_count = Add(retry_count, 1)
        IfCondition LessThan(retry_count, max_retries) ThenBlock: {
            PrintMessage("Retrying...")
            Sleep(1000)  // Wait 1 second
        }
    }
}

IfCondition Not(success) ThenBlock: {
    PrintMessage("Operation failed after all retries")
}
```

### Pattern 3: Input Validation

```ailang
valid = False
attempts = 0

WhileLoop And(Not(valid), LessThan(attempts, 3)) {
    PrintMessage("Enter a number between 1 and 10:")
    input = GetUserInput()
    num = StringToNumber(input)
    
    IfCondition And(GreaterEqual(num, 1), LessEqual(num, 10)) ThenBlock: {
        valid = True
        PrintMessage("Valid input!")
    } ElseBlock: {
        attempts = Add(attempts, 1)
        remaining = Subtract(3, attempts)
        IfCondition GreaterThan(remaining, 0) ThenBlock: {
            PrintMessage("Invalid. Attempts remaining:")
            PrintNumber(remaining)
        }
    }
}

IfCondition Not(valid) ThenBlock: {
    PrintMessage("Too many failed attempts")
}
```

## Message Passing *(Design Proposal — Not Implemented in `./ailang.x`)*

> **Compiler Status:** `SendMessage` and `ReceiveMessage` exist only as reserved tokens in `Library.CLexerKeywords.ailang` (and `=>` is not a lexer token). Neither construct is parsed or compiled by `./ailang.x`. For real inter-thread or inter-process message passing, use a `FixedPool` ring buffer with `LibraryImport.ThreadTrampoline` (see `AILANG Concurrency and Systems Program.md`) or Unix domain sockets (`LibraryImport.Socket` / `LibraryImport.MessagePort`).

### Proposed `SendMessage` / `ReceiveMessage` Syntax (Reference Only)

```ailang
// Proposed signal / channel send syntax (not compiled by ./ailang.x)
// SendMessage.ChannelName
// SendMessage.DataChannel(data=>value, priority=>1)

// Proposed receive block syntax
// ReceiveMessage.DataChannel {
//     PrintMessage("Message received\n")
// }
```

## Implementation Status

### ✅ FULLY WORKING (in `./ailang.x`)
- `IfCondition` with `ThenBlock:` / `ElseBlock:`
- `WhileLoop` with all condition types
- `BreakLoop` (alias `ExitLoop`) and `ContinueLoop`
- `Fork` with `TrueBlock:` / `FalseBlock:`
- `Branch` with `Case <val>:` / `Default:` (including jump-table optimization for dense integer literals `0..63`)
- `ForEvery item in arr` (for built-in `ArrayCreate` arrays)
- Boolean literals (`True` / `False`) and `Null`
- Numeric conditions (`0` = false, non-zero = true)
- Function call conditions and nested control structures

### ⚠️ PARTIAL / CAVEATS
- `TryBlock:` / `CatchError:` / `FinallyBlock:` — parsed, but `CompileStmt_Try` unconditionally skips `CatchError:` (no runtime exception mechanism; use explicit error return values)
- `UntilCondition` — lowered in `-hdl` backend only; not handled in x86-64 `Compile_Node`
- Very deep recursion/nesting may hit stack frame limits

### ❌ RESERVED TOKENS ONLY (Not Parsed / Not Compiled on x86-64)
- `EveryInterval`
- `SendMessage` / `ReceiveMessage`
- `ForLoop i from start to end` / `DoWhile` (use `WhileLoop`)

## Performance Considerations

### Optimization Guidelines

1. **Condition Simplification**
   ```ailang
   // Good: Simple condition
   WhileLoop LessThan(i, max) { ... }
   
   // Avoid: Complex nested conditions in loop
   WhileLoop And(Or(a, b), And(c, Not(d))) { ... }
   ```

2. **Loop Invariant Hoisting**
   ```ailang
   // Good: Calculate once
   limit = Multiply(size, 2)
   WhileLoop LessThan(i, limit) { ... }
   
   // Avoid: Recalculate each iteration
   WhileLoop LessThan(i, Multiply(size, 2)) { ... }
   ```

3. **Early Exit Patterns**
   ```ailang
   // Use BreakLoop (or a flag for multi-loop exit)
   i = 0
   WhileLoop LessThan(i, count) {
       IfCondition EqualTo(ArrayGet(array, i), target) ThenBlock: {
           BreakLoop
       }
       i = Add(i, 1)
   }
   ```

### Memory Management in Loops

```ailang
// GOOD: Proper cleanup
WhileLoop condition {
    buffer = Allocate(1024)
    ProcessData(buffer)
    Deallocate(buffer, 1024)  // Clean up each iteration
}

// BAD: Memory leak
WhileLoop condition {
    buffer = Allocate(1024)
    ProcessData(buffer)
    // Missing Deallocate!
}
```

## Compiler Implementation

The parser now implements consistent flow control with:

1. **Flat structure** - No unnecessary nesting
2. **Uniform syntax** - All structures follow similar patterns
3. **Direct compilation** - Efficient label-based jumps
4. **Clear semantics** - Parser matches programmer intent

### Assembly Generation

Flow control compiles to efficient x86-64:
- Conditions evaluate to RAX (0=false, non-zero=true)
- Modern conditional jumps (JZ, JNZ, etc.)
- Automatic label management
- Proper stack frame handling

## Test Coverage

### Comprehensive Test Suite

AILANG includes a flow control regression test harness (`dev/compiler-regression/flow_control_test_harness.ailang`) that validates all syntax patterns. The test suite covers:

**Section 1: Basic If-Then-Else**
- Boolean literal conditions (`True`/`False`)  
- Numeric conditions (0 = false, non-zero = true)
- Variable conditions
- Function call conditions (`GreaterThan`, `LessThan`, etc.)

**Section 2: WhileLoop** 
- Basic counting loops
- Variable-based termination
- Nested loops
- Complex conditions with `And()`/`Or()`
- Note: Test expects sum of 10+7+4+1 = 22 (not 40)

**Section 3: Loop Control**
- BreakLoop workarounds (setting exit conditions)
- ContinueLoop workarounds (using if-else patterns)

**Section 4: Advanced Patterns**
- State machine implementation
- Mathematical algorithms (factorial)
- Early exit patterns
- Complex nested conditions

**Section 5: Edge Cases**
- Zero-iteration loops
- Single-iteration loops  
- Deeply nested conditions (3+ levels)
- Empty loop bodies

### Test Results

Current test harness results:
```
Total Tests Run: 26
Tests Passed: 26
Tests Failed: 0
Success Rate: 100%
```

All flow control patterns compile and execute correctly with the updated syntax.

### Running Tests

To validate flow control after any changes:
```bash
./ailang.x dev/compiler-regression/flow_control_test_harness.ailang
./a.out
```

---

*This manual reflects AILANG v2.0 with the unified flow control syntax implemented after parser fixes. All examples have been tested and verified to compile correctly. The test harness provides 100% coverage of documented flow control patterns.*
