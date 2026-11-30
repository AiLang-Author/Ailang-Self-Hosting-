# AiLang Pool Memory Model — v1.0

> **Implementation Status (`./ailang.x`):**
> - This document is an early **v1.0 design specification** for an ownership-tracked actor pool memory model (`SharedPool`, `StackPool`, `RegionPool`, `PoolAlloc`/`PoolFree`/`PoolBorrow`, and `-Ounsafe` are **not** implemented in `./ailang.x`).
> - **Important correction to the historical note in §0.1 below:** In the current self-hosting compiler (`./ailang.x`), **`FixedPool` variables ARE globally accessible across `_start`, `SubRoutine`s, and `Function`s** via the global `R15` pool table register (`Scope_SaveAndClear` preserves all `VarType.POOL` entries across function boundaries).
> - For the current production memory and pool implementation (`FixedPool`, `LinkagePool`, `Allocate`/`Deallocate`), see **`Memory Management Reference Manual.md`** and **`LinkagePool_Pointers Reference Manual.md`**.

## 0. Scope
This document specifies AiLang’s **Pool Memory Model**: allocation, ownership, lifetimes, concurrency, and safety guarantees. Pools are a **language primitive** and replace raw `malloc`/`free` and global heap models.

---

### 0.1 Historical Note: Early Prototype Context Isolation *(Superseded in Self-Hosted Compiler)*

*(Note: In an early prototype interpreter/compiler, functions had isolated pool tables and could not read `MainPool.shared_var`. In the current self-hosted `./ailang.x` compiler, `FixedPool` is global via `R15` and accessible from both `Function`s and `SubRoutine`s, though passing explicit parameters or `LinkagePool` pointers to `Function`s remains good practice for modularity.)*

#### ✓ Parameter Passing
```ailang
Function.ProcessData {
    Input: data_ptr: Address
    Body: {
        // Use passed pointer explicitly
    }
}
```

#### ✓ Global `FixedPool` Access (Supported in `./ailang.x`)
```ailang
FixedPool.MainPool {
    "shared_var": Initialize=42, CanChange=True
}

Function.ReadShared {
    Output: Integer
    Body: {
        // Valid in ./ailang.x: R15 is preserved across all Function and SubRoutine calls
        ReturnValue(MainPool.shared_var)
    }
}
```

---

## 1. Philosophy (v1.0 Ownership Spec)
- **Explicit, not implicit**: All memory lives in named pools.  
- **Deterministic**: Pools control lifetime, allocation policy, and capacity.  
- **Safe**: Ownership transfer is tracked; no dangling pointers.  
- **Performant**: Pools support fixed-size, dynamic, and zero-copy usage with no GC overhead.  
- **Composable**: Pools integrate with loops/actors, making memory part of concurrency, not a separate subsystem.

---

## 2. Pool Types (v1.0 Spec vs Current Compiler)

| Pool Type          | v1.0 Spec Description                                                      | Current `./ailang.x` Status |
|--------------------|----------------------------------------------------------------------------|-----------------------------|
| **FixedPool**      | Pre-allocated, constant capacity. Fastest, predictable footprint.          | **Implemented** (`R15` global table; `-hdl` supports `MaximumLength`/`ElementType`) |
| **DynamicPool**    | Grows on demand up to a maximum. Allocations may trigger expansion.        | **Implemented as `FixedPool` alias** on x86-64 (use `LibraryImport.Arrays` for dynamic growth) |
| **LinkagePool**    | Typed heap structs with `@` field access and `Direction=` contracts.       | **Implemented** (via `AllocateLinkage` / `FreeLinkage`) |
| **SharedPool**     | Multiple actors share access with atomic counters for safe concurrency.    | Unimplemented proposal |
| **StackPool**      | LIFO allocation/free pattern. Ideal for recursive or temporary workloads.  | Unimplemented proposal |
| **RegionPool**     | Allocations freed en masse when region is reset; no per-object free.       | Provided by `LibraryImport.Arena` (`Arena_Reset()`, `Arena_ScratchBegin`/`End`) |

---

## 3. Proposed Pool Declaration (Design Spec)

```ailang
FixedPool.Messages {
  "buffer": ElementType=Byte, MaximumLength=1024
  "slots": ElementType=Address, MaximumLength=32
  "policy": Initialize="zero"
}
```
- Each field declares element type, capacity, and optional init policy.
- Pools are declared at top-level file scope.

## 4. Proposed Allocation & Free (Design Spec)
```ailang
msg = PoolAlloc(Messages.slots)
PoolFree(Messages.slots, msg)
```
- `PoolAlloc(pool)` returns an owned object (pointer, slice, or struct).
- `PoolFree(pool, obj)` returns memory to the pool.
- *(In `./ailang.x` today, use `Allocate(size)` / `Deallocate(ptr, size)` or `AllocateLinkage(LinkagePool.T)` / `FreeLinkage(ptr, LinkagePool.T)`.)*

## 5. Proposed Ownership Semantics
- Exactly one owner per object at a time.
- Ownership may transfer via:
  - `LoopSend` (move semantics).
  - `PoolBorrow` (read-only access, cannot escape scope).

## 6. Proposed Safety Policies
- **Bounds Checking**: Proposed runtime bounds checking (not active on x86-64; `-Ounsafe` is not a CLI flag in `./ailang.x`).
- **Init Policy**: `Initialize=0` ensures deterministic start state.
- **Debug Integration**: `DebugMemory.Dump(addr, size, "label")` is active at `-D3`/`-D4`.

## 7. Proposed Concurrency Integration
Pools in the v1.0 actor proposal were designed to integrate with `LoopActor`:

```ailang
FixedPool.Mailbox {
  "msgs": ElementType=Text, MaximumLength=128
  "policy": Initialize="zero"
}

LoopActor.Logger {
  LoopReceive m {
    case "log":
      slot = PoolAlloc(Mailbox.msgs)
      StoreString(slot, m)
      PrintMessage("Logged:")
      PrintMessage(m)
      PoolFree(Mailbox.msgs, slot)
  }
}
```

## 8. Proposed Buffer Reuse with Zero-Copy
```ailang
FixedPool.Network {
  "frames": ElementType=Byte, MaximumLength=8192
  "policy": Initialize="pattern"
}

LoopActor.Net {
  LoopReceive packet {
    case data:
      buf = PoolAlloc(Network.frames)
      MemoryCopy(buf, data, StringLength(data))
      LoopSend(Consumer, buf)   // Ownership transfers here
  }
}
```

## 9. Performance Guidance
- Prefer `FixedPool` for hot-path global scalars/pointers (`MOV RAX, [R15 + offset]`).
- Use `LibraryImport.Arena` (`Arena_Reset()`, `Arena_ScratchBegin()` / `Arena_ScratchEnd()`) for batch/region workloads.
- Align large buffer allocations to 64-byte cache lines for throughput.
