# Mathematical Notation & Infix Operators in AILang

AILang supports **mathematical infix symbols** alongside its canonical named operator functions (`Add`, `Multiply`, `Power`, etc.), compiling both forms to identical native x86-64 code.

> **Important — Explicit Parentheses Instead of Implicit Precedence:**
> AILang intentionally does **not** use an implicit PEMDAS/BODMAS precedence table. Every binary infix operation **must** be enclosed in its own pair of parentheses `(lhs op rhs)`. Parentheses make evaluation order 100% explicit and eliminate precedence bugs.

### Supported Infix & Prefix Operators

#### Arithmetic Operators
- `(a + b)` — Addition (`Add(a, b)`)
- `(a - b)` — Subtraction (`Subtract(a, b)`)
- `-x` — Unary negation (`Subtract(0, x)`)
- `(a * b)` — Multiplication (`Multiply(a, b)`)
- `(a / b)` — Integer division (`Divide(a, b)`, truncates toward zero)
- `(a % b)` — Modulo / remainder (`Modulo(a, b)`)
- `(a ^ b)` — **Exponentiation** (`Power(a, b)`) — *Note: `^` is math power, NOT bitwise XOR!*

#### Comparison Operators (return `1` or `0`)
- `(a > b)` — Greater than (`GreaterThan(a, b)`)
- `(a < b)` — Less than (`LessThan(a, b)`)
- `(a >= b)` — Greater than or equal (`GreaterEqual(a, b)`)
- `(a <= b)` — Less than or equal (`LessEqual(a, b)`)
- `(a == b)` — Equal to (`EqualTo(a, b)`)
- `(a != b)` — Not equal to (`NotEqual(a, b)`)

#### Bitwise Operators
- `(a & b)` — Bitwise AND (`BitwiseAnd(a, b)`)
- `(a | b)` — Bitwise OR (`BitwiseOr(a, b)`)
- `(a << n)` — Left shift (`LeftShift(a, n)`)
- `(a >> n)` — Arithmetic right shift (`RightShift(a, n)`, preserves sign bit)
- `~a` — Bitwise NOT (`BitwiseNot(a)`)
- `BitwiseXor(a, b)` — Bitwise XOR (function form only — avoids `^` collision with `Power`)

#### Logical Operators
- `(a && b)` — Short-circuit logical AND (`And(a, b)`)
- `(a || b)` — Short-circuit logical OR (`Or(a, b)`)
- `!a` — Logical NOT (`Not(a)`)

### Explicit Grouping Rule

Each `(...)` pair wraps **one** binary operator. Multi-step formulas nest parentheses to state the exact evaluation order:

1. **Parentheses `()` are mandatory** around every binary infix operation.
2. **One binary operator per `(...)`** — write `((4 * a) * c)`, not `(4 * a * c)`.
3. **Named primitives and infix freely mix** — e.g., `SquareRoot(((b ^ 2) - ((4 * a) * c)))`.

### Examples

```ailang
SubRoutine.Main {
    mass = 2
    c = 300
    energy = (mass * (c ^ 2))                        // E = m * c^2

    G = 10
    m1 = 50
    m2 = 20
    r = 5
    force = ((G * (m1 * m2)) / (r ^ 2))              // Newton's law (integer form)

    a = 1
    b = -5
    c_term = 6
    disc = ISqrt(((b ^ 2) - ((4 * a) * c_term)))
    root1 = (((-b) + disc) / (2 * a))                // Quadratic root -> 3

    result = ((2 ^ 3) + (4 * 5))                     // 8 + 20 = 28
    PrintNumber(result)
    PrintMessage("\n")
}

RunTask(Main)
```

> **Note on Floating-Point Math:** Standard arithmetic operators (`+`, `-`, `*`, `/`, `^`) operate on 64-bit signed integers. For IEEE-754 `binary64` floating-point math, use `Float_Add`, `Float_Sub`, `Float_Mul`, `Float_Div`, `Float_Sqrt`, `Float_Pow`, etc. (see `AILANG Arithmetic and Mathematical Ope.md`).
