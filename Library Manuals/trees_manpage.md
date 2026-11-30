# Library.Trees(ailang)

## NAME
`Library.Trees` — self-balancing `AVL.*` and multi-way `BTree.*` search trees (`Librarys/Library.Trees.ailang`)

## SYNOPSIS
```ailang
LibraryImport.Trees
```
> Requires: `LibraryImport.Arrays` (pulled in by `Library.Trees.ailang`)

## DESCRIPTION

`Librarys/Library.Trees.ailang` provides two string-keyed search tree implementations built on `Library.Arrays`:

1. **`AVL.*`** — height-balanced binary search tree storing `(key: Address, value: Address)` string pairs with automatic single/double rotations on insert.
2. **`BTree.*`** — order-parameterized multi-way search tree storing sorted `(key: Address, value: Address)` pairs in `Array`-backed nodes with child splitting.

> **Implementation & Known Bug Note:**
> 1. An earlier draft of this manpage described a page-sized integer-keyed `Trees.new` / `Trees.insert` / `Trees.range` API. The actual functions implemented in `Librarys/Library.Trees.ailang` are the `AVL.*` and `BTree.*` functions documented below.
> 2. `Librarys/Library.Trees.ailang` line 73 (`AVL.UpdateHeight`) currently contains a legacy 0-argument `ReturnValue()` statement which must be changed to `ReturnValue(0)` before `./ailang.x` will parse `LibraryImport.Trees`.

---

## AVL TREE API (`AVL.*`)

### `AVL.Create`
```
Function.AVL.Create
    Output: Address (AVL tree handle)
```
Allocates and returns an empty AVL tree handle (`root`, `size`, `height`).

### `AVL.Insert`
```
Function.AVL.Insert
    Input:  tree: Address
    Input:  key: Address (NUL-terminated string)
    Input:  value: Address (NUL-terminated string)
    Output: Integer (1 on new insert, 0 on update of existing key)
```
Inserts or updates `(key, value)` (storing owned string copies) and rebalances the path from the root using `AVL.RotateLeft` / `AVL.RotateRight`.

### `AVL.Search`
```
Function.AVL.Search
    Input:  tree: Address
    Input:  key: Address (NUL-terminated string)
    Output: Address (stored value string pointer, or Collections.XNULL = -1 if not found)
```

### Internal / Node Helpers
- `AVL.CreateNode(key, value)` — allocates a 5-slot node (`key`, `value`, `left`, `right`, `height`)
- `AVL.GetHeight(node)` — returns node height (`0` for empty node)
- `AVL.GetBalance(node)` — returns `height(left) - height(right)`
- `AVL.RotateRight(tree, y)` / `AVL.RotateLeft(tree, x)` — tree rotation helpers

---

## B-TREE API (`BTree.*`)

### `BTree.Create`
```
Function.BTree.Create
    Input:  order: Integer (minimum degree t, e.g. 4)
    Output: Address (BTree handle)
```
Creates an empty B-Tree with minimum degree `order` (max `2 * order - 1` keys per node).

### `BTree.Insert`
```
Function.BTree.Insert
    Input:  tree: Address
    Input:  key: Address (NUL-terminated string)
    Input:  value: Address (NUL-terminated string)
    Output: Integer (1 on insert)
```
Inserts `(key, value)` into `tree`, splitting full root/child nodes via `BTree.SplitChild` and `BTree.InsertNonFull`.

### `BTree.Search`
```
Function.BTree.Search
    Input:  node: Address (pass RDMEM_64(tree, 0) or root node from Array.Get(tree, 0))
    Input:  key: Address (NUL-terminated string)
    Output: Address (value pointer, or Collections.XNULL = -1 if not found)
```

---

## EXAMPLE

```ailang
LibraryImport.Trees

SubRoutine.Main {
    Arena_Init()

    // B-Tree example (order = 4)
    bt = BTree.Create(4)
    BTree.Insert(bt, "apple",  "100")
    BTree.Insert(bt, "banana", "200")
    BTree.Insert(bt, "cherry", "150")

    root = Array.Get(bt, 0)
    val  = BTree.Search(root, "cherry")
    IfCondition NotEqual(val, Collections.XNULL) ThenBlock: {
        PrintMessage(val)   // 150
        PrintMessage("\n")
    }
}

RunTask(Main)
```

---

## SEE ALSO
- `Library.Arrays` / `Library.Array` — underlying dynamic array and collection primitives
- `Library.Hash` — open-addressing CRC32 hash table for unordered O(1) key-value lookup

## COPYRIGHT
Copyright (c) 2026 Sean Collins, 2 Paws Machine and Engineering.
Licensed under the Sean Collins Software License (SCSL).
