# Library.Arena(ailang)

## NAME

`Library.Arena` — slab-based memory allocator for AILang

## SYNOPSIS

```
LibraryImport.Arena
```

> Imported by most standard libraries (`LibraryImport.Arrays`, `LibraryImport.Hash`, etc.). Standalone programs using `Allocate` / `Deallocate` directly must include `LibraryImport.Arena` and call `Arena_Init()` at startup. Safe to import multiple times — the compiler deduplicates.

---

## DESCRIPTION

`Library.Arena` is AILang's unified memory allocator. It replaces direct
`mmap`/`munmap` syscalls with a slab allocator that routes allocations
to fixed-size pools, dramatically reducing syscall overhead for the
small, frequent allocations common in compiler and systems code.

The user-facing interface is two primitives exposed by the compiler:

```
ptr = Allocate(size)        // allocate `size` bytes, returns Address
Deallocate(ptr, size)       // return `size` bytes at `ptr` to the pool
```

These compile directly to `Arena_Alloc` and `Arena_Free`. You do not
call `Arena_Alloc` / `Arena_Free` directly in normal code.

`StringConcat` and `NumberToString` call `Arena_Alloc` when this library
is imported; if it is not, they `mmap` a small buffer so tiny programs
still compile. Real apps should `Arena_Init()`.

### Architecture

The Arena uses **13 fixed-size slab pools** (`24` bytes up to `65,536` bytes) plus a power-of-two `LargeMmapCache` (`128 KiB` to `4 MiB` buckets) and direct `mmap` for oversized blocks. Each slab maintains an XOR-guarded free list (`ArenaGuard.secret`) and a bump pointer into 4 MiB `mmap`'d chunks. Freed slots return to the free list and are reused before new bump space is consumed.

| Slab | Max allocation size |
|------|-------------------|
| Slab24 | 24 bytes |
| Slab32 | 32 bytes |
| Slab64 | 64 bytes |
| Slab128 | 128 bytes |
| Slab256 | 256 bytes |
| Slab512 | 512 bytes |
| Slab1024 | 1 024 bytes |
| Slab2048 | 2 048 bytes |
| Slab4096 | 4 096 bytes |
| Slab8192 | 8 192 bytes |
| Slab16384 | 16 384 bytes |
| Slab32768 | 32 768 bytes |
| Slab65536 | 65 536 bytes |
| LargeMmapCache / direct `mmap` | > 65 536 bytes |

`Allocate(n)` routes to the smallest slab that fits `n`. Allocations larger than 65,536 bytes use `LargeMmapCache` (power-of-two buckets from 128 KiB to 4 MiB) or direct `mmap` and **can** be individually freed with `Deallocate(ptr, size)` using their matching allocation size.

---

## FUNCTIONS

The following are internal functions available when building libraries
or tools that need fine-grained control. Normal application code uses
`Allocate` / `Deallocate` only.

---

### `Arena_Init`

```
Function.Arena_Init
    Output: Integer    // 1 on success
```

Initializes all 13 slab pools, the large-mmap cache, and the free-list pointer guard (`getrandom` syscall 318). **Must be called explicitly at program startup** (e.g. at the start of `SubRoutine.Main`) before calling `Allocate` or `AllocateLinkage`, unless another initializer (`Arrays_EnsureArena`, `Hash.New`, etc.) calls it first.

---

### `Arena_Alloc`

```
Function.Arena_Alloc
    Input:  size: Integer
    Output: Address
```

Unified allocator. Routes to the appropriate slab based on `size`.
Returns a valid `Address` on success, `0` on failure. This is the
function `Allocate(n)` compiles to.

---

### `Arena_Free`

```
Function.Arena_Free
    Input: ptr:  Address
    Input: size: Integer
```

Returns `ptr` to the appropriate slab free list (or `LargeMmapCache` / `munmap` for `> 65536` bytes) based on `size`. This is the function `Deallocate(ptr, size)` compiles to.

**Critical Warning:** Never pass `size = 0` or a mismatched `size` to `Deallocate(ptr, size)`! Because `LessEqual(0, 24)` is true, `Deallocate(ptr, 0)` routes `ptr` into `Slab24` and **corrupts `Slab24.free_list`**. Always pass the exact byte count used in `Allocate(size)`.

---

### `Arena_Reset`

```
Function.Arena_Reset
    (no arguments, no return value)
```

Resets all slabs to empty without releasing the underlying `mmap`
chunks back to the kernel. Subsequent allocations reuse the same
physical memory. Extra overflow chunks (grown beyond the initial chunk)
are released via `munmap`; only the first chunk per slab is kept.

**Use case:** Called between passes in the compiler, between files in
grep, or any time a large working set can be discarded atomically.
Much cheaper than `Arena_FreeAll` followed by `Arena_Init` because
the initial chunks stay mapped.

---

### `Arena_FreeAll`

```
Function.Arena_FreeAll
    (no arguments, no return value)
```

Releases all `mmap`'d memory for all slabs and the general arena back
to the kernel. After this call the Arena is unusable until `Arena_Init`
is called again. Normally only called at process exit.

---

### `Arena_MmapDirect`

```
Function.Arena_MmapDirect
    Input:  size: Integer
    Output: Address
```

Allocates `size` bytes directly from the kernel via `mmap`, rounded up
to the nearest page (4096 bytes). Bypasses all slab logic. Used
internally by the slab initializers and by callers that need page-
aligned memory (e.g. DFA state buffers in the regex engine).

---

### `Arena_ArrayDestroy`

```
Function.Arena_ArrayDestroy
    Input: arr: Address
```

Frees an Arena-backed array created by the internal array primitives.
The allocation size is stored in the 8 bytes immediately before `arr`;
`Arena_ArrayDestroy` reads it and routes to the correct slab free.
Do not call this on arbitrary pointers — only on arrays created by
`Arena_ArrayCreate`.

---

## MEMORY LAYOUT

Each slab chunk is a contiguous `mmap`'d region. The first 8 bytes of
each chunk store a pointer to the next chunk (linked list for overflow).
Allocation bumps `next` forward by the slab's slot size. When `next`
reaches `end` a new chunk is `mmap`'d and linked.

```
Chunk layout:
  [0-7]    → next chunk pointer (0 if last)
  [8 ...]  → slot 0, slot 1, slot 2, ...
              ↑ Slab.next starts here on init
```

Free list slots reuse the first 8 bytes of a freed slot to store the
next free pointer (intrusive linked list, zero extra overhead).

---

## PERFORMANCE NOTES

- **Small allocations (≤ 4096 bytes):** O(1) — free list pop or bump
  pointer increment. No syscall after initial chunk setup.
- **Large allocations (> 4096 bytes):** One `mmap` syscall per
  allocation that overflows `ArenaGeneral`'s current chunk.
- **`Arena_Reset` vs `Arena_FreeAll`:** Prefer `Arena_Reset` in hot
  paths. It costs one pass over slab metadata (constant) with no
  syscalls for the kept chunks.
- **The mmap boundary:** Each `mmap` call costs ~0.005 µs (C) /
  ~0.010 µs (AILang) in isolation. Repeated calls in tight loops
  are the primary memory performance bottleneck — the slab design
  exists specifically to minimize call frequency, not per-call cost.

---

## CONSTANTS & ADDITIONAL HELPERS

```ailang
ArenaConst.CHUNK_SIZE              // size of each mmap'd slab chunk (default: 4194304 = 4 MiB)
Arena_ArrayCreate(capacity)        // allocate size-prefixed array in Arena
Arena_ArrayResize(old_arr, cap)    // resize Arena-backed array
Arena_ScratchBegin()               // begin temporary scratch region
Arena_ScratchAlloc(size)           // bump-allocate in scratch region
Arena_ScratchEnd()                 // reset scratch region
Arena_Report()                     // print slab usage statistics
```

---

## EXAMPLE

```ailang
LibraryImport.Arena

SubRoutine.Main {
    Arena_Init()

    // Normal use — Allocate / Deallocate with matching size
    buf = Allocate(256)
    WRMEM_8(buf, 0, 72)   // 'H'
    WRMEM_8(buf, 1, 0)    // NUL
    Deallocate(buf, 256)

    // Large buffer (> 65536 bytes -> LargeMmapCache, freed with matching size)
    big = Allocate(1048576)
    Deallocate(big, 1048576)

    // Reset all slabs between passes
    Arena_Reset()
}

RunTask(Main)
```

---

## SEE ALSO

`Allocate` (compiler primitive),
`Deallocate` (compiler primitive),
`Library.StringUtils`,
`Library.Regex_Thompson`

---

## VERSION

Current allocator. Replaced earlier direct-mmap design that caused
RSS growth exceeding 11 GB on large grep workloads due to per-call
allocation churn. Slab design reduces Arena calls from millions to
thousands on typical workloads.

## COPYRIGHT

Copyright (c) 2026 Sean Collins, 2 Paws Machine and Engineering.
Licensed under the Sean Collins Software License (SCSL).
