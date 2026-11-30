# Functions & SubRoutines Reference Manual

## Overview

AI Lang provides two distinct callable code constructs: **Functions** and **SubRoutines**. While they may appear similar, they serve different purposes and have different characteristics. Understanding when to use each is crucial for writing efficient, maintainable AI Lang code.

**Key Distinction:**
- **Functions** return values and can accept parameters with type declarations
- **SubRoutines** perform actions without formal parameter passing, optimized for side effects

---

## Table of Contents

1. [Functions](#functions)
2. [SubRoutines](#subroutines)
3. [Key Differences](#key-differences)
4. [Parameter Passing](#parameter-passing)
5. [Return Values](#return-values)
6. [Calling Conventions](#calling-conventions)
7. [Use Cases](#use-cases)
8. [Best Practices](#best-practices)
9. [Advanced Patterns](#advanced-patterns)
10. [Performance Considerations](#performance-considerations)

---

## Functions

### Definition

Functions are callable units that accept typed parameters and return a value. They follow a structured declaration with explicit input/output specifications.

### Syntax

```ailang
Function.FunctionName {
    Input: param1: Type
    Input: param2: Type
    // (or parenthesized on one line: Input: (param1: Type, param2: Type))
    Output: ReturnType
    Body: {
        // Function body
        ReturnValue(result)
    }
}
```

> **Important Parser Rule:** When declaring multiple parameters, either put each parameter on its own `Input:` line or wrap a comma-separated list in parentheses: `Input: (a: Integer, b: Integer)`. Writing `Input: a: Integer, b: Integer` without parentheses only parses the first parameter! Also avoid naming a user function after a built-in operator keyword like `Add` or `Subtract`.

### Basic Example

```ailang
Function.AddTwo {
    Input: a: Integer
    Input: b: Integer
    Output: Integer
    Body: {
        result = Add(a, b)
        ReturnValue(result)
    }
}

// Call the function (inside SubRoutine.Main or another Function)
sum = AddTwo(5, 10)
PrintNumber(sum)  // 15
```

### Multiple Parameters

```ailang
Function.CalculateVolume {
    Input: length: Integer
    Input: width: Integer
    Input: height: Integer
    Output: Integer
    Body: {
        area = Multiply(length, width)
        volume = Multiply(area, height)
        ReturnValue(volume)
    }
}

vol = CalculateVolume(10, 5, 3)
```

### No Parameters

```ailang
Function.GetPi {
    Output: Integer
    Body: {
        // Return fixed-point representation of Pi
        ReturnValue(31416)
    }
}

pi = GetPi()
```

### LinkagePool Parameters

Functions can accept `LinkagePool` types as parameters (accessed with `@` notation; requires `LibraryImport.Arena` for `AllocateLinkage`):

```ailang
LinkagePool.Person {
    "name": Initialize=""
    "age": Initialize=0
    "id": Initialize=0
}

Function.GetPersonAge {
    Input: person: LinkagePool.Person
    Output: Integer
    Body: {
        ReturnValue(person@age)
    }
}

// Usage
person = AllocateLinkage(LinkagePool.Person)
person@age = 30

age = GetPersonAge(person)
```

### Complex Return Types

```ailang
Function.CreatePerson {
    Input: name: Address
    Input: age: Integer
    Output: LinkagePool.Person
    Body: {
        person = AllocateLinkage(LinkagePool.Person)
        person@name = name
        person@age = age
        person@id = GenerateId()
        
        ReturnValue(person)
    }
}
```

---

## SubRoutines

### Definition

SubRoutines are zero-parameter callable units that execute a sequence of statements. In the self-hosting compiler (`./ailang.x`), every `SubRoutine` builds its own stack frame (`RBP`), so bare variables (`x = 1`) are **local to that `SubRoutine`**, not shared globals. Shared state across `SubRoutine`s **must** be stored in a `FixedPool`.

### Syntax

```ailang
SubRoutine.RoutineName {
    // Statements
}
```

### Basic Example

```ailang
SubRoutine.PrintGreeting {
    PrintMessage("Hello, World!\n")
}

// Call the subroutine (note: bare identifier, NOT a string literal)
RunTask(PrintGreeting)
```

### Working with Shared Global State (`FixedPool`)

```ailang
// Global pool for communication across SubRoutines
FixedPool.CounterState {
    "counter": Initialize=0, CanChange=True
}

SubRoutine.IncrementCounter {
    CounterState.counter = Add(CounterState.counter, 1)
}

SubRoutine.PrintCounter {
    PrintMessage("Counter: ")
    PrintNumber(CounterState.counter)
    PrintMessage("\n")
}

// Usage (inside SubRoutine.Main)
SubRoutine.Main {
    RunTask(IncrementCounter)
    RunTask(IncrementCounter)
    RunTask(PrintCounter)  // Counter: 2
}

RunTask(Main)
```

### Passing Values to SubRoutines via `FixedPool`

```ailang
FixedPool.Stats {
    "value": Initialize=0, CanChange=True
    "total": Initialize=0, CanChange=True
    "count": Initialize=0, CanChange=True
}

SubRoutine.AddToStats {
    // Reads Stats.value set by caller
    Stats.total = Add(Stats.total, Stats.value)
    Stats.count = Add(Stats.count, 1)
}

SubRoutine.PrintAverage {
    IfCondition GreaterThan(Stats.count, 0) ThenBlock: {
        avg = Divide(Stats.total, Stats.count)
        PrintMessage("Average: ")
        PrintNumber(avg)
        PrintMessage("\n")
    }
}

// Usage (inside SubRoutine.Main)
SubRoutine.Main {
    Stats.value = 10
    RunTask(AddToStats)
    Stats.value = 20
    RunTask(AddToStats)
    RunTask(PrintAverage)  // Average: 15
}

RunTask(Main)
```

### Return from SubRoutine

SubRoutines can exit early with ReturnValue:

```ailang
SubRoutine.ProcessData {
    IfCondition EqualTo(data_valid, 0) ThenBlock: {
        PrintMessage("Invalid data\n")
        ReturnValue(0)  // Exit early
    }
    
    // Continue processing
    ProcessValidData()
}
```

---

## Key Differences

### Comparison Table

| Feature | Function | SubRoutine |
|---------|----------|------------|
| Parameters | Explicit, typed | Implicit (global variables) |
| Return Value | Required | Optional (via ReturnValue) |
| Calling | `result = FunctionName(args)` | `RunTask(RoutineName)` |
| State | Parameters + locals | Global + FixedPool |
| Type Safety | Strong (parameter types) | Weak (global state) |
| Performance | Function call overhead | Minimal overhead |
| Use Case | Computation, transformation | Side effects, orchestration |

### When to Use Functions

✓ **Use Functions when:**
- You need to return a value
- You want type-safe parameter passing
- The operation is a pure computation
- You want to enforce input/output contracts
- The code will be reused with different inputs

Example:
```ailang
Function.Factorial {
    Input: n: Integer
    Output: Integer
    Body: {
        IfCondition LessEqual(n, 1) ThenBlock: {
            ReturnValue(1)
        }
        
        prev = Factorial(Subtract(n, 1))
        result = Multiply(n, prev)
        ReturnValue(result)
    }
}
```

### When to Use SubRoutines

✓ **Use SubRoutines when:**
- You're performing side effects (I/O, state changes)
- You're orchestrating multiple operations
- You don't need to return a value
- You're working with shared global state
- Performance is critical (minimal overhead)

Example:
```ailang
SubRoutine.InitializeSystem {
    PrintMessage("Initializing...\n")
    Config.status = STATUS_INITIALIZING
    RunTask(LoadConfiguration)
    RunTask(ConnectDatabase)
    Config.status = STATUS_READY
    PrintMessage("System ready\n")
}
```

---

## Parameter Passing

### Function Parameters

Functions use System V AMD64 calling convention for parameters:

**Register allocation (up to 6 parameters max):**
```
1st parameter: RDI
2nd parameter: RSI
3rd parameter: RDX
4th parameter: RCX
5th parameter: R8
6th parameter: R9
(> 6 parameters rejected by semantic check; pass a LinkagePool or Array)
```

Example with 6 parameters (using parenthesized `Input:` list or separate `Input:` lines):
```ailang
Function.ProcessRecord {
    Input: (id: Integer, value: Integer, flags: Integer,
            timestamp: Integer, source: Integer, dest: Integer)
    Output: Integer
    Body: {
        // All 6 parameters passed in registers
        result = Compute(id, value, flags, timestamp, source, dest)
        ReturnValue(result)
    }
}
```

### SubRoutine Communication

Because each `SubRoutine` has its own local stack frame, `SubRoutine`s communicate exclusively via `FixedPool` fields:

```ailang
FixedPool.DoubleIO {
    "input_value":   Initialize=0, CanChange=True
    "output_result": Initialize=0, CanChange=True
}

SubRoutine.DoubleValue {
    DoubleIO.output_result = Multiply(DoubleIO.input_value, 2)
}

// Usage (inside SubRoutine.Main)
DoubleIO.input_value = 10
RunTask(DoubleValue)
PrintNumber(DoubleIO.output_result)  // 20
```

### Best Practice: Named Communication

```ailang
FixedPool.ProcessorState {
    "input_data": Initialize=0
    "output_data": Initialize=0
    "status": Initialize=0
    "error_code": Initialize=0
}

SubRoutine.ProcessData {
    // Read from input
    data = ProcessorState.input_data
    
    // Validate
    IfCondition EqualTo(data, 0) ThenBlock: {
        ProcessorState.status = STATUS_ERROR
        ProcessorState.error_code = ERR_INVALID_INPUT
        ReturnValue(0)
    }
    
    // Process
    result = TransformData(data)
    
    // Write to output
    ProcessorState.output_data = result
    ProcessorState.status = STATUS_SUCCESS
}
```

---

## Return Values

### Function Returns

Functions **must** return a value:

```ailang
Function.IsEven {
    Input: n: Integer
    Output: Integer
    Body: {
        remainder = Modulo(n, 2)
        IfCondition EqualTo(remainder, 0) ThenBlock: {
            ReturnValue(1)  // True
        } ElseBlock: {
            ReturnValue(0)  // False
        }
        // Compiler ensures all paths return
    }
}
```

### Multiple Return Points

```ailang
Function.SafeDivide {
    Input: a: Integer
    Input: b: Integer
    Output: Integer
    Body: {
        // Early return on error
        IfCondition EqualTo(b, 0) ThenBlock: {
            ReturnValue(0)
        }
        
        // Normal computation
        result = Divide(a, b)
        ReturnValue(result)
    }
}
```

### SubRoutine Returns (Optional)

SubRoutines can exit early with `ReturnValue(0)` (an expression argument is required by the parser):

```ailang
SubRoutine.ValidateAndProcess {
    IfCondition LessThan(ProcessorState.input_data, 0) ThenBlock: {
        PrintMessage("Invalid input\n")
        ProcessorState.error_code = 1
        ReturnValue(0)  // Exit early
    }
    
    // Continue processing
    ProcessValidInput()
}
```

---

## Calling Conventions

### Calling Functions

Direct call with arguments:

```ailang
result = FunctionName(arg1, arg2, arg3)
```

**Stack before call:**
```
[local variables]
[saved registers]
RSP →
```

**Stack during call:**
```
[local variables]
[saved registers]
[return address]    ← pushed by CALL
RBP → [saved RBP]   ← function prologue
[function locals]
RSP →
```

### Calling SubRoutines

Use `RunTask` with a bare identifier (inside a `Function` or `SubRoutine`, `RoutineName()` also works; at file scope in the main file, `RunTask(Main)` is required):

```ailang
RunTask(RoutineName)
```

**Compiled to:**
```asm
; Call subroutine (SubRoutine prologue sets up its own RBP stack frame)
CALL RoutineName
```

### Nested Calls

Functions can call other functions:

```ailang
Function.Hypotenuse {
    Input: a: Integer
    Input: b: Integer
    Output: Integer
    Body: {
        a_sq = Square(a)
        b_sq = Square(b)
        sum = Add(a_sq, b_sq)
        result = ISqrt(sum)
        ReturnValue(result)
    }
}

Function.Square {
    Input: x: Integer
    Output: Integer
    Body: {
        ReturnValue(Multiply(x, x))
    }
}
```

SubRoutines can call other SubRoutines:

```ailang
SubRoutine.Initialize {
    RunTask(LoadConfig)
    RunTask(ConnectDB)
    RunTask(StartServer)
}

SubRoutine.LoadConfig {
    // Load configuration
}

SubRoutine.ConnectDB {
    // Connect to database
}

SubRoutine.StartServer {
    // Start server
}
```

---

## Use Cases

### Functions: Computations

```ailang
Function.Fibonacci {
    Input: n: Integer
    Output: Integer
    Body: {
        IfCondition LessThan(n, 2) ThenBlock: {
            ReturnValue(n)
        }
        
        n1 = Fibonacci(Subtract(n, 1))
        n2 = Fibonacci(Subtract(n, 2))
        ReturnValue(Add(n1, n2))
    }
}
```

### Functions: Data Transformation

```ailang
Function.NormalizeScore {
    Input: score: Integer
    Input: max_score: Integer
    Output: Integer
    Body: {
        // Scale to 0-100
        normalized = Divide(Multiply(score, 100), max_score)
        ReturnValue(normalized)
    }
}
```

### SubRoutines: I/O Operations

```ailang
FixedPool.IOState {
    "filename": Initialize=0, CanChange=True
    "data": Initialize=0, CanChange=True
    "bytes_read": Initialize=0, CanChange=True
}

SubRoutine.LoadFile {
    // IOState.filename must be set before calling
    file = FileOpen(IOState.filename, 0, 0)
    IfCondition GreaterEqual(file, 0) ThenBlock: {
        IOState.bytes_read = FileGetSize(file)
        FileClose(file)
        IOState.data = ReadTextFile(IOState.filename)
    }
}
```

### SubRoutines: State Management

```ailang
FixedPool.SessionState {
    "user_id": Initialize=0
    "logged_in": Initialize=0
    "session_time": Initialize=0
}

SubRoutine.LoginUser {
    // Assumes user_id is set
    SessionState.logged_in = 1
    SessionState.session_time = GetCurrentTime()
    PrintMessage("User logged in\n")
}

SubRoutine.LogoutUser {
    SessionState.logged_in = 0
    SessionState.session_time = 0
    PrintMessage("User logged out\n")
}
```

---

## Best Practices

### 1. Function Naming

Use verb-noun patterns for functions that return values:

```ailang
Function.CalculateTotal { ... }
Function.GetUserName { ... }
Function.FindMaxValue { ... }
Function.ConvertToString { ... }
```

### 2. SubRoutine Naming

Use imperative verbs for SubRoutines that perform actions:

```ailang
SubRoutine.Initialize { ... }
SubRoutine.ProcessData { ... }
SubRoutine.UpdateDisplay { ... }
SubRoutine.CleanupResources { ... }
```

### 3. Single Responsibility

Each function/subroutine should have one clear purpose:

```ailang
// Good - single purpose
Function.IsValidEmail {
    Input: email: Address
    Output: Integer
    Body: {
        has_at = StringContains(email, "@")
        has_dot = StringContains(email, ".")
        ReturnValue(And(has_at, has_dot))
    }
}

// Bad - multiple purposes
Function.ValidateAndSendEmail {
    Input: email: Address
    Output: Integer
    Body: {
        // Validation AND sending in one function
        // Should be split
        ReturnValue(0)
    }
}
```

### 4. Parameter Count

Keep parameter counts within the 6-parameter hardware register limit:

```ailang
// Good - 3 parameters
Function.CreateDate {
    Input: year: Integer
    Input: month: Integer
    Input: day: Integer
    Output: Integer
    Body: { ... }
}

// Better - use LinkagePool for many parameters
LinkagePool.DateComponents {
    "year": Initialize=0
    "month": Initialize=0
    "day": Initialize=0
    "hour": Initialize=0
    "minute": Initialize=0
    "second": Initialize=0
}

Function.CreateDateTime {
    Input: components: LinkagePool.DateComponents
    Output: Integer
    Body: { ... }
}
```

### 5. Error Handling

Return error codes or use FixedPool flags:

```ailang
// Function with error return
Function.SafeOperation {
    Input: value: Integer
    Output: Integer
    Body: {
        IfCondition LessThan(value, 0) ThenBlock: {
            ReturnValue(-1)  // Error code
        }
        
        result = ProcessValue(value)
        ReturnValue(result)
    }
}

// SubRoutine with error flag (check status return values explicitly; TryBlock/CatchError is a stub)
FixedPool.ErrorState {
    "has_error": Initialize=0, CanChange=True
    "error_code": Initialize=0, CanChange=True
}

SubRoutine.RiskyOperation {
    rc = PerformOperation()
    IfCondition LessThan(rc, 0) ThenBlock: {
        ErrorState.has_error = 1
        ErrorState.error_code = rc
    }
}
```

---

## Advanced Patterns

### Function Pointers (`AddressOf` + `CallIndirect`) & Dispatch Simulation

AILang supports indirect calls through function pointers via `AddressOf(FuncName)` and `CallIndirect(fn_ptr [, arg1 .. arg6])`, as well as `Branch`-based dispatch:

```ailang
Function.DoubleIt {
    Input: x: Integer
    Output: Integer
    Body: {
        ReturnValue(Multiply(x, 2))
    }
}

// Indirect function pointer call:
// fn = AddressOf(DoubleIt)
// res = CallIndirect(fn, 21)   // -> 42
```

```ailang
FixedPool.Operation {
    "type": Initialize=0  // 1=add, 2=multiply, 3=divide
    "operand": Initialize=0
}

Function.ApplyOperation {
    Input: value: Integer
    Output: Integer
    Body: {
        Branch Operation.type {
            Case 1: {
                ReturnValue(Add(value, Operation.operand))
            }
            Case 2: {
                ReturnValue(Multiply(value, Operation.operand))
            }
            Case 3: {
                ReturnValue(Divide(value, Operation.operand))
            }
        }
        ReturnValue(value)
    }
}
```

### State Machine Pattern

```ailang
FixedPool.Machine {
    "state": Initialize=0
}

SubRoutine.ProcessEvent {
    // Assumes event_type is set globally
    
    Branch Machine.state {
        Case STATE_IDLE: {
            RunTask(HandleIdleEvent)
        }
        Case STATE_PROCESSING: {
            RunTask(HandleProcessingEvent)
        }
        Case STATE_ERROR: {
            RunTask(HandleErrorEvent)
        }
    }
}
```

### Recursive Functions

```ailang
Function.GCD {
    Input: a: Integer
    Input: b: Integer
    Output: Integer
    Body: {
        IfCondition EqualTo(b, 0) ThenBlock: {
            ReturnValue(a)
        }
        
        remainder = Modulo(a, b)
        result = GCD(b, remainder)
        ReturnValue(result)
    }
}
```

### Builder Pattern

```ailang
FixedPool.BuilderState {
    "input_val": Initialize=0, CanChange=True
    "width":     Initialize=0, CanChange=True
    "height":    Initialize=0, CanChange=True
    "depth":     Initialize=0, CanChange=True
}

SubRoutine.SetWidth {
    BuilderState.width = BuilderState.input_val
}

SubRoutine.SetHeight {
    BuilderState.height = BuilderState.input_val
}

SubRoutine.SetDepth {
    BuilderState.depth = BuilderState.input_val
}

Function.Build {
    Output: Integer
    Body: {
        volume = Multiply(BuilderState.width, BuilderState.height)
        volume = Multiply(volume, BuilderState.depth)
        ReturnValue(volume)
    }
}
```

---

## Performance Considerations

### Function & SubRoutine Call Overhead

Both `Function` and `SubRoutine` emit standard x86-64 stack frame prologues and epilogues:
1. Save return address (`CALL`)
2. `PUSH RBP; MOV RBP, RSP; SUB RSP, frame_size` (plus any used callee-saved linear-scan registers)
3. Execute body
4. Restore registers and stack frame (`MOV RSP, RBP; POP RBP`)
5. Return (`RET`)

### Inlining (`InlineFunction` and Manual Inlining)

For small hot-path functions, declare `InlineFunction.Name { ... }` so the compiler expands the body inline at call sites (or inline trivial arithmetic directly):

```ailang
InlineFunction.SimpleAdd {
    Input: a: Integer
    Input: b: Integer
    Output: Integer
    Body: {
        ReturnValue(Add(a, b))
    }
}
```

```ailang
// Instead of calling a function repeatedly
WhileLoop LessThan(i, 1000000) {
    result = SimpleAdd(i, 1)  // Million function calls
    i = result
}

// Inline the operation
WhileLoop LessThan(i, 1000000) {
    i = Add(i, 1)  // Direct operation
}
```

### Tail Call Optimization

AI Lang doesn't automatically optimize tail calls, so deep recursion uses stack:

```ailang
// This will use O(n) stack space
Function.SumToN {
    Input: n: Integer
    Output: Integer
    Body: {
        IfCondition LessEqual(n, 0) ThenBlock: {
            ReturnValue(0)
        }
        
        prev = SumToN(Subtract(n, 1))
        ReturnValue(Add(n, prev))
    }
}

// Use iteration for better performance
Function.SumToN_Iterative {
    Input: n: Integer
    Output: Integer
    Body: {
        sum = 0
        i = 1
        WhileLoop LessEqual(i, n) {
            sum = Add(sum, i)
            i = Add(i, 1)
        }
        ReturnValue(sum)
    }
}
```

---

## Summary

### Functions

**Purpose:** Return values from computations  
**Strengths:** Type safety, clear contracts, composability  
**Weaknesses:** Call overhead, parameter passing complexity  
**Use for:** Calculations, transformations, queries  

### SubRoutines

**Purpose:** Perform side effects and orchestration  
**Strengths:** Low overhead, simple state management  
**Weaknesses:** Global state dependency, no type safety  
**Use for:** I/O, state changes, system operations  

### Decision Guide

```
Need to return a value? → Function
Performing side effects? → SubRoutine
Type safety important? → Function
Performance critical? → SubRoutine
Many parameters? → Function with LinkagePool
Simple state changes? → SubRoutine with FixedPool
```

---

**Copyright © 2025 Sean Collins, 2 Paws Machine and Engineering**  
**AI Lang Compiler - Functions & SubRoutines Reference Manual**