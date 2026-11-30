# Library.Array and Library.Arrays (ailang)

## NAME

`Library.Array` / `Library.Arrays` — high-performance dynamic arrays and collections (Stack, Queue, List, SHash/IHash, utilities)

## SYNOPSIS

```
LibraryImport.Array
LibraryImport.Arrays
```

> `Library.Arrays` automatically imports `Library.Array`. Most code imports `LibraryImport.Arrays` for the full collection suite.
>
> These are the current, recommended array and basic hash collection libraries. They replace the deprecated `TArrays`, `XArrays`, `THash`, and `HashMap`.

---

## DESCRIPTION

`Library.Array` provides a **flat, high-performance dynamic array** with a 32-byte header and contiguous 8-byte element storage. It features:

- Magic number type tagging for robust `IsArray` checks
- Automatic growth (2× factor) with `Push` / `Insert`
- Rich API: slice, sort (insertion), binary search, reverse, extend, swap, shift, etc.
- Direct pointer arithmetic (no per-element call overhead)
- Safe bounds-checked access (returns 0/NULL on OOB for gets)

`Library.Arrays` builds higher-level collections on top of `Array` (and Arena for some structures):

- **Stack** — thin LIFO wrapper over Array
- **Queue** — ring-buffer FIFO with separate Arena allocation
- **IHash** — integer-keyed chained hash table
- **SHash** — string-keyed chained hash table (with `Addr` variants for pointer values)
- **List** — singly-linked list with append/prepend/pop front/back
- **Util** — sorting, searching, min/max, reverse helpers

These libraries are the foundation for many modern AILang components (JSON, OOP, Trees, etc.).

| Property | Detail |
|----------|--------|
| Element width | 8 bytes (native Integer/Address) |
| Header size | 32 bytes (`[magic, capacity, size, data_ptr]`) |
| Growth | 2× on overflow (Array) |
| Magic | `7133856912` for Array (runtime type safety) |
| Max practical size | ~65536 elements (configurable in FixedPool) |
| Hash load factor (IHash/SHash) | Unbounded (chained) |
| Queue/Stack defaults | 1024 elements |

---

## CORE: Library.Array

### Lifecycle & Introspection

```
Function.Array.Create
    Input:  initial_capacity: Integer
    Output: Address
```
Allocates header + data block. Capacity is rounded up; minimum default 16. Returns header pointer.

```
Function.Array.Destroy
    Input:  arr: Address
```
Frees header and data block. Safe on null.

```
Function.Array.IsArray
    Input:  value: Address
    Output: Integer (1/0)
```
Bulletproof runtime type check using magic number + address range guard.

```
Function.Array.Size
    Input:  arr: Address
    Output: Integer
```

```
Function.Array.Capacity
    Input:  arr: Address
    Output: Integer
```

```
Function.Array.IsEmpty
    Input:  arr: Address
    Output: Integer (1/0)
```

### Element Access

```
Function.Array.Get
    Input:  arr: Address, index: Integer
    Output: Integer (value or 0 on OOB/null)
```

```
Function.Array.Set
    Input:  arr: Address, index: Integer, value: Integer
```
No-op on OOB or null array.

```
Function.Array.First
    Input:  arr: Address
    Output: Integer (or Arrays.NULL)
```

```
Function.Array.Last
    Input:  arr: Address
    Output: Integer (or Arrays.NULL)
```

### Mutation

```
Function.Array.Push
    Input:  arr: Address, value: Integer
```
Appends; grows if needed.

```
Function.Array.Pop
    Input:  arr: Address
    Output: Integer (last value or 0)
```
Does not shrink capacity.

```
Function.Array.Clear
    Input:  arr: Address
```
Sets size=0; capacity unchanged.

```
Function.Array.Insert
    Input:  arr: Address, index: Integer, value: Integer
    Output: Integer (1 on success)
```
Shifts tail right. Clamps index into [0, size].

```
Function.Array.Delete
    Input:  arr: Address, index: Integer
    Output: Integer (deleted value or 0)
```
Shifts tail left.

```
Function.Array.Shift
    Input:  arr: Address
    Output: Integer (first value)
```
Removes and returns element 0, shifts rest left.

```
Function.Array.Resize
    Input:  arr: Address, new_capacity: Integer
    Output: Integer (1)
```
Grows or shrinks backing store (never below current size).

### Search & Order

```
Function.Array.IndexOf
    Input:  arr: Address, value: Integer
    Output: Integer (index or Arrays.NULL)
```

```
Function.Array.Contains
    Input:  arr: Address, value: Integer
    Output: Integer (1/0)
```

```
Function.Array.BinarySearch
    Input:  arr: Address, value: Integer
    Output: Integer (index or Arrays.NULL)
```
Requires sorted array (ascending).

```
Function.Array.InsertSorted
    Input:  arr: Address, value: Integer
    Output: Integer (insertion index)
```
Inserts while maintaining ascending order (linear scan + Insert).

```
Function.Array.Sort
    Input:  arr: Address
```
In-place insertion sort (stable, simple).

```
Function.Array.Reverse
    Input:  arr: Address
```
In-place.

```
Function.Array.Swap
    Input:  arr: Address, idx1: Integer, idx2: Integer
    Output: Integer (1 on success)
```

### Bulk & Views

```
Function.Array.Copy
    Input:  arr: Address
    Output: Address (shallow clone)
```

```
Function.Array.Extend
    Input:  arr: Address, other: Address
```
Appends all elements from `other`.

```
Function.Array.Slice
    Input:  arr: Address, start: Integer, end_idx: Integer
    Output: Address (new array)
```
Supports Python-style negative indices. Returns new independent array.

---

## HIGHER-LEVEL COLLECTIONS: Library.Arrays

### Stack (LIFO, thin Array wrapper)

```
Function.Stack.Create
    Input:  capacity: Integer
    Output: Address
```

```
Function.Stack.Push / Pop / Peek / IsEmpty
```
`Peek` returns `Collections.XERROR` (`-999999`) on empty. All others delegate to `Array`.

### Queue (FIFO ring buffer)

```
Function.Queue.Create
    Input:  capacity: Integer
    Output: Address
```
Uses separate Arena allocation for control block + data ring.

```
Function.Queue.Enqueue
    Input:  queue: Address, value: Integer
    Output: Integer (1 success, 0 full)
```

```
Function.Queue.Dequeue
    Input:  queue: Address
    Output: Integer (value or Collections.XERROR)
```

```
Function.Queue.Destroy
    Input:  queue: Address
```

### IHash — Integer-keyed Chained Hash

```
Function.IHash.Create
    Input:  bucket_count: Integer
    Output: Address
```

```
Function.IHash.Insert
    Input:  hash_table, key: Integer, value: Integer
    Output: 1
```

```
Function.IHash.Lookup
    Input:  hash_table, key: Integer
    Output: value or Collections.XERROR
```

```
Function.IHash.Destroy
    Input:  hash_table: Address
```

### SHash — String-keyed Chained Hash (and Addr variants)

```
Function.SHash.Create / Insert / Lookup / Exists / Delete / Keys / DestroyKeys / Destroy
    Keys: string → integer
```

`SHash.Insert` returns `1` on new key, `0` on update. `SHash.Lookup` and `SHash.Delete` return `Collections.XNULL` (`-1`) on miss. Addr variants (`InsertAddr`, `LookupAddr`, `ExistsAddr`, `DeleteAddr`) store/return `Address` values (`0` on miss).

`SHash.Keys(table)` returns an `Array` of copied string pointers; free that key array and its copied strings with `SHash.DestroyKeys(keys)`.

### Linked List

```
Function.List.Create
    Output: Address
```

```
Function.List.Append / Prepend
    Input:  list: Address, value: Integer
```

```
Function.List.PopFront / PopBack
    Input:  list: Address
    Output: value (0 on empty)
```

```
Function.List.Size / Destroy / DestroyDeep
    Input:  list: Address
```
`DestroyDeep` also frees string values stored in nodes.

### Utilities

```
Function.Util.BinarySearch(arr, target)          // returns index or Collections.XNULL (-1)
Function.Util.QuickSort(arr, low, high)          // in-place quicksort on [low..high]
Function.Util.Partition(arr, low, high)
Function.Util.FindMax(arr) / FindMin(arr) / Reverse(arr)
```

---

## MEMORY & OWNERSHIP

| Structure | Allocation | Responsibility |
|-----------|------------|----------------|
| Array header + data | `Allocate` (slab) | `Array.Destroy` |
| Queue control block | Arena_Alloc64 | `Queue.Destroy` |
| IHash/SHash nodes & buckets | Arena_*24 / Arena_Array | `IHash.Destroy` / `SHash.Destroy` (frees copied keys) |
| List nodes | Arena_Alloc24 | `List.Destroy` (or DestroyDeep) |
| Strings returned by SHash.Keys | `Helpers.StringCopy` → `Allocate` | Caller must `Deallocate` each |

**Important:** `SHash.Keys` returns an Array whose elements are pointers to **copies** of the keys. The hash table still owns the originals. Freeing the returned strings while the table lives is safe for the copies only.

---

## EXAMPLE

```ailang
LibraryImport.Arrays

SubRoutine.Main {
    Arena_Init()

    // --- Dynamic Array ---
    arr = Array.Create(8)
    Array.Push(arr, 10)
    Array.Push(arr, 20)
    Array.Insert(arr, 1, 15)          // [10, 15, 20]
    n   = Array.Size(arr)             // 3
    idx = Array.BinarySearch(arr, 15) // 1
    sub = Array.Slice(arr, 1, 3)      // [15, 20]
    Array.Destroy(sub)
    Array.Destroy(arr)

    // --- Stack ---
    stk = Stack.Create(64)
    Stack.Push(stk, 42)
    v = Stack.Pop(stk)
    Array.Destroy(stk)

    // --- SHash (string -> int) ---
    users = SHash.Create(32)
    SHash.Insert(users, "alice", 1001)
    id  = SHash.Lookup(users, "alice")   // 1001
    has = SHash.Exists(users, "bob")     // 0
    SHash.Destroy(users)

    // --- List ---
    lst = List.Create()
    List.Append(lst, 1)
    List.Prepend(lst, 0)
    first = List.PopFront(lst)           // 0
    List.Destroy(lst)
}

RunTask(Main)
```

---

## SEE ALSO

`Library.Hash` — the newer, faster open-addressing hash table (preferred for most new key-value work)

`Library.Arena` — underlying allocator

`Library.JSON` — uses SHash + Array internally

`Library.OOP` — uses Array + Hash

`Library.Trees` — uses Arrays

`Librarys/deprecated/` — old TArrays, THash, HashMap, XArrays kept for archaeology

---

## VERSION

2026 — Current production implementation. Supersedes all prior array and basic hash collection libraries.

## COPYRIGHT

Copyright (c) 2026 Sean Collins, 2 Paws Machine and Engineering.
Licensed under the Sean Collins Software License (SCSL).
